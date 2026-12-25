"""gdrt.color: Color (immutable RGBA value type, components are floats; `Color()` is opaque black).

Spec: Godot 4.8-stable XML + core/math/color.cpp/.h, color_names.inc, thirdparty/misc/ok_color.h.
"""
from __future__ import annotations

import math as _m

from .errors import GDError
from .vec import (
    VALUE_CLASSES, _NA, _new, _bad_op, _tn, _toflt, fdiv, fround, ffloor, is_equal_approx as _approx, num, rtos_fix,
    _fmod, PI, INF, NAN, f32,
)
from . import vec as _v

_NAMED = (
    ("ALICE_BLUE", 0xF0F8FFFF),
    ("ANTIQUE_WHITE", 0xFAEBD7FF),
    ("AQUA", 0x00FFFFFF),
    ("AQUAMARINE", 0x7FFFD4FF),
    ("AZURE", 0xF0FFFFFF),
    ("BEIGE", 0xF5F5DCFF),
    ("BISQUE", 0xFFE4C4FF),
    ("BLACK", 0x000000FF),
    ("BLANCHED_ALMOND", 0xFFEBCDFF),
    ("BLUE", 0x0000FFFF),
    ("BLUE_VIOLET", 0x8A2BE2FF),
    ("BROWN", 0xA52A2AFF),
    ("BURLYWOOD", 0xDEB887FF),
    ("CADET_BLUE", 0x5F9EA0FF),
    ("CHARTREUSE", 0x7FFF00FF),
    ("CHOCOLATE", 0xD2691EFF),
    ("CORAL", 0xFF7F50FF),
    ("CORNFLOWER_BLUE", 0x6495EDFF),
    ("CORNSILK", 0xFFF8DCFF),
    ("CRIMSON", 0xDC143CFF),
    ("CYAN", 0x00FFFFFF),
    ("DARK_BLUE", 0x00008BFF),
    ("DARK_CYAN", 0x008B8BFF),
    ("DARK_GOLDENROD", 0xB8860BFF),
    ("DARK_GRAY", 0xA9A9A9FF),
    ("DARK_GREEN", 0x006400FF),
    ("DARK_KHAKI", 0xBDB76BFF),
    ("DARK_MAGENTA", 0x8B008BFF),
    ("DARK_OLIVE_GREEN", 0x556B2FFF),
    ("DARK_ORANGE", 0xFF8C00FF),
    ("DARK_ORCHID", 0x9932CCFF),
    ("DARK_RED", 0x8B0000FF),
    ("DARK_SALMON", 0xE9967AFF),
    ("DARK_SEA_GREEN", 0x8FBC8FFF),
    ("DARK_SLATE_BLUE", 0x483D8BFF),
    ("DARK_SLATE_GRAY", 0x2F4F4FFF),
    ("DARK_TURQUOISE", 0x00CED1FF),
    ("DARK_VIOLET", 0x9400D3FF),
    ("DEEP_PINK", 0xFF1493FF),
    ("DEEP_SKY_BLUE", 0x00BFFFFF),
    ("DIM_GRAY", 0x696969FF),
    ("DODGER_BLUE", 0x1E90FFFF),
    ("FIREBRICK", 0xB22222FF),
    ("FLORAL_WHITE", 0xFFFAF0FF),
    ("FOREST_GREEN", 0x228B22FF),
    ("FUCHSIA", 0xFF00FFFF),
    ("GAINSBORO", 0xDCDCDCFF),
    ("GHOST_WHITE", 0xF8F8FFFF),
    ("GOLD", 0xFFD700FF),
    ("GOLDENROD", 0xDAA520FF),
    ("GRAY", 0xBEBEBEFF),
    ("GREEN", 0x00FF00FF),
    ("GREEN_YELLOW", 0xADFF2FFF),
    ("HONEYDEW", 0xF0FFF0FF),
    ("HOT_PINK", 0xFF69B4FF),
    ("INDIAN_RED", 0xCD5C5CFF),
    ("INDIGO", 0x4B0082FF),
    ("IVORY", 0xFFFFF0FF),
    ("KHAKI", 0xF0E68CFF),
    ("LAVENDER", 0xE6E6FAFF),
    ("LAVENDER_BLUSH", 0xFFF0F5FF),
    ("LAWN_GREEN", 0x7CFC00FF),
    ("LEMON_CHIFFON", 0xFFFACDFF),
    ("LIGHT_BLUE", 0xADD8E6FF),
    ("LIGHT_CORAL", 0xF08080FF),
    ("LIGHT_CYAN", 0xE0FFFFFF),
    ("LIGHT_GOLDENROD", 0xFAFAD2FF),
    ("LIGHT_GRAY", 0xD3D3D3FF),
    ("LIGHT_GREEN", 0x90EE90FF),
    ("LIGHT_PINK", 0xFFB6C1FF),
    ("LIGHT_SALMON", 0xFFA07AFF),
    ("LIGHT_SEA_GREEN", 0x20B2AAFF),
    ("LIGHT_SKY_BLUE", 0x87CEFAFF),
    ("LIGHT_SLATE_GRAY", 0x778899FF),
    ("LIGHT_STEEL_BLUE", 0xB0C4DEFF),
    ("LIGHT_YELLOW", 0xFFFFE0FF),
    ("LIME", 0x00FF00FF),
    ("LIME_GREEN", 0x32CD32FF),
    ("LINEN", 0xFAF0E6FF),
    ("MAGENTA", 0xFF00FFFF),
    ("MAROON", 0xB03060FF),
    ("MEDIUM_AQUAMARINE", 0x66CDAAFF),
    ("MEDIUM_BLUE", 0x0000CDFF),
    ("MEDIUM_ORCHID", 0xBA55D3FF),
    ("MEDIUM_PURPLE", 0x9370DBFF),
    ("MEDIUM_SEA_GREEN", 0x3CB371FF),
    ("MEDIUM_SLATE_BLUE", 0x7B68EEFF),
    ("MEDIUM_SPRING_GREEN", 0x00FA9AFF),
    ("MEDIUM_TURQUOISE", 0x48D1CCFF),
    ("MEDIUM_VIOLET_RED", 0xC71585FF),
    ("MIDNIGHT_BLUE", 0x191970FF),
    ("MINT_CREAM", 0xF5FFFAFF),
    ("MISTY_ROSE", 0xFFE4E1FF),
    ("MOCCASIN", 0xFFE4B5FF),
    ("NAVAJO_WHITE", 0xFFDEADFF),
    ("NAVY_BLUE", 0x000080FF),
    ("OLD_LACE", 0xFDF5E6FF),
    ("OLIVE", 0x808000FF),
    ("OLIVE_DRAB", 0x6B8E23FF),
    ("ORANGE", 0xFFA500FF),
    ("ORANGE_RED", 0xFF4500FF),
    ("ORCHID", 0xDA70D6FF),
    ("PALE_GOLDENROD", 0xEEE8AAFF),
    ("PALE_GREEN", 0x98FB98FF),
    ("PALE_TURQUOISE", 0xAFEEEEFF),
    ("PALE_VIOLET_RED", 0xDB7093FF),
    ("PAPAYA_WHIP", 0xFFEFD5FF),
    ("PEACH_PUFF", 0xFFDAB9FF),
    ("PERU", 0xCD853FFF),
    ("PINK", 0xFFC0CBFF),
    ("PLUM", 0xDDA0DDFF),
    ("POWDER_BLUE", 0xB0E0E6FF),
    ("PURPLE", 0xA020F0FF),
    ("REBECCA_PURPLE", 0x663399FF),
    ("RED", 0xFF0000FF),
    ("ROSY_BROWN", 0xBC8F8FFF),
    ("ROYAL_BLUE", 0x4169E1FF),
    ("SADDLE_BROWN", 0x8B4513FF),
    ("SALMON", 0xFA8072FF),
    ("SANDY_BROWN", 0xF4A460FF),
    ("SEA_GREEN", 0x2E8B57FF),
    ("SEASHELL", 0xFFF5EEFF),
    ("SIENNA", 0xA0522DFF),
    ("SILVER", 0xC0C0C0FF),
    ("SKY_BLUE", 0x87CEEBFF),
    ("SLATE_BLUE", 0x6A5ACDFF),
    ("SLATE_GRAY", 0x708090FF),
    ("SNOW", 0xFFFAFAFF),
    ("SPRING_GREEN", 0x00FF7FFF),
    ("STEEL_BLUE", 0x4682B4FF),
    ("TAN", 0xD2B48CFF),
    ("TEAL", 0x008080FF),
    ("THISTLE", 0xD8BFD8FF),
    ("TOMATO", 0xFF6347FF),
    ("TRANSPARENT", 0xFFFFFF00),
    ("TURQUOISE", 0x40E0D0FF),
    ("VIOLET", 0xEE82EEFF),
    ("WEB_GRAY", 0x808080FF),
    ("WEB_GREEN", 0x008000FF),
    ("WEB_MAROON", 0x800000FF),
    ("WEB_PURPLE", 0x800080FF),
    ("WHEAT", 0xF5DEB3FF),
    ("WHITE", 0xFFFFFFFF),
    ("WHITE_SMOKE", 0xF5F5F5FF),
    ("YELLOW", 0xFFFF00FF),
    ("YELLOW_GREEN", 0x9ACD32FF),
)


_NAMED_BY_KEY = {n.replace("_", ""): c for n, c in _NAMED}


def _hex_to_rgba(h):
    return ((h >> 24) & 0xFF) / 255.0, ((h >> 16) & 0xFF) / 255.0, ((h >> 8) & 0xFF) / 255.0, (h & 0xFF) / 255.0


def _parse_col4(s, ofs):
    c = s[ofs]
    if "0" <= c <= "9":
        return ord(c) - 48
    if "a" <= c <= "f":
        return ord(c) - 97 + 10
    if "A" <= c <= "F":
        return ord(c) - 65 + 10
    return -1


def _parse_col8(s, ofs):
    return _parse_col4(s, ofs) * 16 + _parse_col4(s, ofs + 1)


def _clampi(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


class Color:
    __slots__ = ("r", "g", "b", "a")

    def __init__(self, a=_NA, b=_NA, c=_NA, d=_NA):
        ta = type(a)
        if ta is float and type(b) is float and type(c) is float:
            if d is _NA:
                self.r = a
                self.g = b
                self.b = c
                self.a = 1.0
                return
            if type(d) is float:
                self.r = a
                self.g = b
                self.b = c
                self.a = d
                return
        if a is _NA:
            self.r = 0.0
            self.g = 0.0
            self.b = 0.0
            self.a = 1.0
            return
        tb = type(b)
        tc = type(c)
        if (ta is int or ta is float) and (tb is int or tb is float) and (tc is int or tc is float):
            td = type(d)
            if d is _NA or td is int or td is float:
                self.r = float(a)
                self.g = float(b)
                self.b = float(c)
                self.a = 1.0 if d is _NA else float(d)
                return
        if ta is Color:
            if b is _NA:
                self.r = a.r
                self.g = a.g
                self.b = a.b
                self.a = a.a
                return
            if c is _NA and (tb is float or tb is int):
                self.r = a.r
                self.g = a.g
                self.b = a.b
                self.a = float(b)
                return
        if isinstance(a, str):
            if b is _NA or (c is _NA and (tb is float or tb is int)):
                col = Color.html(a) if Color.html_is_valid(a) else Color.named(a)
                self.r = col.r
                self.g = col.g
                self.b = col.b
                self.a = col.a if b is _NA else float(b)
                return
        if d is _NA and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (a, b, c)):
            self.r = float(a)
            self.g = float(b)
            self.b = float(c)
            self.a = 1.0
            return
        raise GDError("Invalid call. Nonexistent constructor 'Color(%s)'." % ", ".join(_tn(v) for v in (a, b, c, d) if v is not _NA))

    @staticmethod
    def _mk(r, g, b, a):
        x = _new(Color)
        x.r = r
        x.g = g
        x.b = b
        x.a = a
        return x

    # -- members
    @property
    def r8(self):
        return int(_clampi(fround(self.r * 255.0), 0.0, 255.0))

    @property
    def g8(self):
        return int(_clampi(fround(self.g * 255.0), 0.0, 255.0))

    @property
    def b8(self):
        return int(_clampi(fround(self.b * 255.0), 0.0, 255.0))

    @property
    def a8(self):
        return int(_clampi(fround(self.a * 255.0), 0.0, 255.0))

    @property
    def h(self):
        return self._get_h()

    @property
    def s(self):
        return self._get_s()

    @property
    def v(self):
        return max(self.r, self.g, self.b)

    @property
    def ok_hsl_h(self):
        return self._okhsl()[0]

    @property
    def ok_hsl_s(self):
        return self._okhsl()[1]

    @property
    def ok_hsl_l(self):
        return self._okhsl()[2]

    def _with(self, name, v):
        if name in ("r", "g", "b", "a"):
            v = _toflt(v)
            vals = {"r": self.r, "g": self.g, "b": self.b, "a": self.a}
            vals[name] = v
            return Color._mk(vals["r"], vals["g"], vals["b"], vals["a"])
        if name in ("r8", "g8", "b8", "a8"):
            if type(v) is float:
                v = int(v)
            elif type(v) is not int:
                raise GDError(f"Invalid assignment of property or key '{name}' with value of type '{_tn(v)}' on a base object of type 'Color'.")
            val = _clampi(v, 0, 255) / 255.0
            vals = {"r": self.r, "g": self.g, "b": self.b, "a": self.a}
            vals[name[0]] = val
            return Color._mk(vals["r"], vals["g"], vals["b"], vals["a"])
        if name in ("h", "s", "v"):
            v = _toflt(v)
            h, s, val = self._get_h(), self._get_s(), self.v
            if name == "h":
                h = v
            elif name == "s":
                s = v
            else:
                val = v
            return Color.from_hsv(h, s, val, self.a)
        if name in ("ok_hsl_h", "ok_hsl_s", "ok_hsl_l"):
            v = _toflt(v)
            h, s, l = self._okhsl()
            if name == "ok_hsl_h":
                h = v
            elif name == "ok_hsl_s":
                s = v
            else:
                l = v
            return Color.from_ok_hsl(h, s, l, self.a)
        raise GDError(f"Invalid set index '{name}' (on base: 'Color') with value of type '{_tn(v)}'")

    def _setitem(self, i, v):
        if i in (0, 1, 2, 3):
            return self._with("rgba"[i], v)
        raise GDError(f"Out of bounds set index '{i}' (on base: '{self!r}')")

    def __getitem__(self, i):
        if i == 0:
            return self.r
        if i == 1:
            return self.g
        if i == 2:
            return self.b
        if i == 3:
            return self.a
        raise GDError(f"Out of bounds get index '{i}' (on base: '{self!r}')")

    def __eq__(self, o):
        return type(o) is Color and self.r == o.r and self.g == o.g and self.b == o.b and self.a == o.a

    def __ne__(self, o):
        return not (type(o) is Color and self.r == o.r and self.g == o.g and self.b == o.b and self.a == o.a)

    def __hash__(self):
        return hash((self.r, self.g, self.b, self.a))

    def __bool__(self):
        return not (self.r == 0.0 and self.g == 0.0 and self.b == 0.0 and self.a == 1.0)

    def __lt__(self, o):
        _bad_op("<", self, o)

    __le__ = __gt__ = __ge__ = __lt__

    def __str__(self):
        return "(" + ", ".join(num(c, 4) for c in (self.r, self.g, self.b, self.a)) + ")"

    def __repr__(self):
        return f"Color({self.r!r}, {self.g!r}, {self.b!r}, {self.a!r})"

    def var_str(self):
        return "Color(" + ", ".join(rtos_fix(c) for c in (self.r, self.g, self.b, self.a)) + ")"

    # -- operators
    def __add__(self, o):
        if type(o) is Color:
            r = _new(Color)
            r.r = self.r + o.r
            r.g = self.g + o.g
            r.b = self.b + o.b
            r.a = self.a + o.a
            return r
        _bad_op("+", self, o)

    def __sub__(self, o):
        if type(o) is Color:
            r = _new(Color)
            r.r = self.r - o.r
            r.g = self.g - o.g
            r.b = self.b - o.b
            r.a = self.a - o.a
            return r
        _bad_op("-", self, o)

    def __neg__(self):
        return Color._mk(1.0 - self.r, 1.0 - self.g, 1.0 - self.b, 1.0 - self.a)

    def __pos__(self):
        return self

    def __mul__(self, o):
        t = type(o)
        if t is Color:
            return Color._mk(self.r * o.r, self.g * o.g, self.b * o.b, self.a * o.a)
        if t is float or t is int:
            return Color._mk(self.r * o, self.g * o, self.b * o, self.a * o)
        _bad_op("*", self, o)

    def __rmul__(self, o):
        _bad_op("*", o, self)

    def __truediv__(self, o):
        t = type(o)
        if t is Color:
            return Color._mk(fdiv(self.r, o.r), fdiv(self.g, o.g), fdiv(self.b, o.b), fdiv(self.a, o.a))
        if t is float or t is int:
            if o != 0:
                return Color._mk(self.r / o, self.g / o, self.b / o, self.a / o)
            return Color._mk(fdiv(self.r, o), fdiv(self.g, o), fdiv(self.b, o), fdiv(self.a, o))
        _bad_op("/", self, o)

    def __radd__(self, o):
        _bad_op("+", o, self)

    def __rsub__(self, o):
        _bad_op("-", o, self)

    def __rtruediv__(self, o):
        _bad_op("/", o, self)

    # -- methods
    def lerp(self, to, w):
        r = _new(Color)
        r.r = self.r + (to.r - self.r) * w
        r.g = self.g + (to.g - self.g) * w
        r.b = self.b + (to.b - self.b) * w
        r.a = self.a + (to.a - self.a) * w
        return r

    def darkened(self, amount):
        k = 1.0 - amount
        return Color._mk(self.r * k, self.g * k, self.b * k, self.a)

    def lightened(self, amount):
        return Color._mk(self.r + (1.0 - self.r) * amount, self.g + (1.0 - self.g) * amount,
                         self.b + (1.0 - self.b) * amount, self.a)

    def blend(self, over):
        sa = 1.0 - over.a
        ra = self.a * sa + over.a
        if ra == 0:
            return Color._mk(0.0, 0.0, 0.0, 0.0)
        return Color._mk((self.r * self.a * sa + over.r * over.a) / ra, (self.g * self.a * sa + over.g * over.a) / ra,
                         (self.b * self.a * sa + over.b * over.a) / ra, ra)

    def inverted(self):
        return Color._mk(1.0 - self.r, 1.0 - self.g, 1.0 - self.b, self.a)

    def get_luminance(self):
        return 0.2126 * self.r + 0.7152 * self.g + 0.0722 * self.b

    def clamp(self, lo=None, hi=None):
        if lo is None:
            lo = Color._mk(0.0, 0.0, 0.0, 0.0)
        if hi is None:
            hi = Color._mk(1.0, 1.0, 1.0, 1.0)

        def c(v, a, b):
            return a if v < a else (b if v > b else v)
        return Color._mk(c(self.r, lo.r, hi.r), c(self.g, lo.g, hi.g), c(self.b, lo.b, hi.b), c(self.a, lo.a, hi.a))

    def is_equal_approx(self, o):
        return _approx(self.r, o.r) and _approx(self.g, o.g) and _approx(self.b, o.b) and _approx(self.a, o.a)

    def srgb_to_linear(self):
        def f(c):
            return c * (1.0 / 12.92) if c < 0.04045 else _powf((c + 0.055) * (1.0 / (1.0 + 0.055)), 2.4)
        return Color._mk(f(self.r), f(self.g), f(self.b), self.a)

    def linear_to_srgb(self):
        def f(c):
            return 12.92 * c if c < 0.0031308 else (1.0 + 0.055) * _powf(c, 1.0 / 2.4) - 0.055
        return Color._mk(f(self.r), f(self.g), f(self.b), self.a)

    # -- packing
    def _pack(self, order, bits):
        mx = 255.0 if bits == 8 else 65535.0
        mask = 0xFF if bits == 8 else 0xFFFF
        c = 0
        comps = {"r": self.r, "g": self.g, "b": self.b, "a": self.a}
        for k in order:
            c = (c << bits) | (int(fround(comps[k] * mx)) & mask)
        if bits == 16 and c >= 1 << 63:
            c -= 1 << 64  # to_*64() return a (signed) int64 in GDScript
        return c

    def to_argb32(self):
        return self._pack("argb", 8)

    def to_abgr32(self):
        return self._pack("abgr", 8)

    def to_rgba32(self):
        return self._pack("rgba", 8)

    def to_argb64(self):
        return self._pack("argb", 16)

    def to_abgr64(self):
        return self._pack("abgr", 16)

    def to_rgba64(self):
        return self._pack("rgba", 16)

    def to_html(self, with_alpha=True):
        def hx(v):
            n = int(fround(v * 255.0))
            n = 0 if n < 0 else (255 if n > 255 else n)
            return "%02x" % n
        s = hx(self.r) + hx(self.g) + hx(self.b)
        if with_alpha:
            s += hx(self.a)
        return s

    # -- hsv
    def _get_h(self):
        mn = min(self.r, self.g, self.b)
        mx = max(self.r, self.g, self.b)
        delta = mx - mn
        if delta == 0.0:
            return 0.0
        if self.r == mx:
            h = (self.g - self.b) / delta
        elif self.g == mx:
            h = 2 + (self.b - self.r) / delta
        else:
            h = 4 + (self.r - self.g) / delta
        h /= 6.0
        if h < 0.0:
            h += 1.0
        return h

    def _get_s(self):
        mn = min(self.r, self.g, self.b)
        mx = max(self.r, self.g, self.b)
        return (mx - mn) / mx if mx != 0.0 else 0.0

    @staticmethod
    def from_hsv(h, s, v, alpha=1.0):
        if s == 0.0:
            return Color._mk(v, v, v, alpha)
        h *= 6.0
        h = _fmod(h, 6.0)
        i = int(ffloor(h))
        f = h - i
        p = v * (1.0 - s)
        q = v * (1.0 - s * f)
        t = v * (1.0 - s * (1.0 - f))
        if i == 0:
            return Color._mk(v, t, p, alpha)
        if i == 1:
            return Color._mk(q, v, p, alpha)
        if i == 2:
            return Color._mk(p, v, t, alpha)
        if i == 3:
            return Color._mk(p, q, v, alpha)
        if i == 4:
            return Color._mk(t, p, v, alpha)
        return Color._mk(v, p, q, alpha)

    def _okhsl(self):
        h, s, l = _srgb_to_okhsl(self.r, self.g, self.b)
        return (0.0 if h != h else _clampi(h, 0.0, 1.0), 0.0 if s != s else _clampi(s, 0.0, 1.0),
                0.0 if l != l else _clampi(l, 0.0, 1.0))

    @staticmethod
    def from_ok_hsl(h, s, l, alpha=1.0):
        r, g, b = _okhsl_to_srgb(h, s, l)
        c = Color._mk(r, g, b, alpha).clamp()
        return c

    # -- constructors from numbers / text
    @staticmethod
    def from_rgba8(r8, g8, b8, a8=255):
        return Color._mk(r8 / 255.0, g8 / 255.0, b8 / 255.0, a8 / 255.0)

    @staticmethod
    def hex(h):
        h &= 0xFFFFFFFF
        return Color._mk(*_hex_to_rgba(h))

    @staticmethod
    def hex64(h):
        h &= 0xFFFFFFFFFFFFFFFF
        a = (h & 0xFFFF) / 65535.0
        h >>= 16
        b = (h & 0xFFFF) / 65535.0
        h >>= 16
        g = (h & 0xFFFF) / 65535.0
        h >>= 16
        r = (h & 0xFFFF) / 65535.0
        return Color._mk(r, g, b, a)

    @staticmethod
    def html_is_valid(code):
        if not code:
            return False
        pos = 1 if code[0] == "#" else 0
        n = len(code) - pos
        if n not in (3, 4, 6, 8):
            return False
        return all(ch in "0123456789abcdefABCDEF" for ch in code[pos:])

    @staticmethod
    def html(rgba):
        if not rgba:
            return Color()
        pos = 1 if rgba[0] == "#" else 0
        n = len(rgba) - pos
        a = 1.0
        if n == 3:
            r = _parse_col4(rgba, pos) / 15.0
            g = _parse_col4(rgba, pos + 1) / 15.0
            b = _parse_col4(rgba, pos + 2) / 15.0
        elif n == 4:
            r = _parse_col4(rgba, pos) / 15.0
            g = _parse_col4(rgba, pos + 1) / 15.0
            b = _parse_col4(rgba, pos + 2) / 15.0
            a = _parse_col4(rgba, pos + 3) / 15.0
        elif n == 6:
            r = _parse_col8(rgba, pos) / 255.0
            g = _parse_col8(rgba, pos + 2) / 255.0
            b = _parse_col8(rgba, pos + 4) / 255.0
        elif n == 8:
            r = _parse_col8(rgba, pos) / 255.0
            g = _parse_col8(rgba, pos + 2) / 255.0
            b = _parse_col8(rgba, pos + 4) / 255.0
            a = _parse_col8(rgba, pos + 6) / 255.0
        else:
            raise GDError(f"Invalid color code: {rgba}.")
        if r < 0.0 or g < 0.0 or b < 0.0 or a < 0.0:
            raise GDError(f"Invalid color code: {rgba}.")
        return Color._mk(r, g, b, a)

    @staticmethod
    def named(name, default=None):
        key = "".join(ch for ch in name if ch not in " -_'.").upper()
        h = _NAMED_BY_KEY.get(key)
        if h is None:
            if default is not None:
                return default
            raise GDError(f"Invalid color name: {name}.")
        return Color.hex(h)

    @staticmethod
    def from_string(s, default):
        if Color.html_is_valid(s):
            return Color.html(s)
        return Color.named(s, default)

    @staticmethod
    def from_rgbe9995(rgbe):
        r = float(rgbe & 0x1FF)
        g = float((rgbe >> 9) & 0x1FF)
        b = float((rgbe >> 18) & 0x1FF)
        e = float((rgbe >> 27) & 0x1F)
        m = 2.0 ** (e - 15.0 - 9.0)
        return Color._mk(r * m, g * m, b * m, 1.0)


def _powf(a, b):
    try:
        return a ** b if a >= 0 else NAN
    except (OverflowError, ZeroDivisionError):
        return INF


# ---------------------------------------------------------------------------------------------------------------------
# OKHSL (port of thirdparty/misc/ok_color.h, Bjorn Ottosson, MIT)
# ---------------------------------------------------------------------------------------------------------------------
def _cbrt(x):
    return _m.cbrt(x)


def _srgb_tf(a):
    return 12.92 * a if 0.0031308 >= a else 1.055 * _powf(a, 0.4166666666666667) - 0.055


def _srgb_tf_inv(a):
    return _powf((a + 0.055) / 1.055, 2.4) if 0.04045 < a else a / 12.92


def _linear_srgb_to_oklab(r, g, b):
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_ = _cbrt(l)
    m_ = _cbrt(m)
    s_ = _cbrt(s)
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def _oklab_to_linear_srgb(L, a, b):
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_
    return (+4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def _compute_max_saturation(a, b):
    if -1.88170328 * a - 0.80936493 * b > 1:
        k0, k1, k2, k3, k4 = +1.19086277, +1.76576728, +0.59662641, +0.75515197, +0.56771245
        wl, wm, ws = +4.0767416621, -3.3077115913, +0.2309699292
    elif 1.81444104 * a - 1.19445276 * b > 1:
        k0, k1, k2, k3, k4 = +0.73956515, -0.45954404, +0.08285427, +0.12541070, +0.14503204
        wl, wm, ws = -1.2684380046, +2.6097574011, -0.3413193965
    else:
        k0, k1, k2, k3, k4 = +1.35733652, -0.00915799, -1.15130210, -0.50559606, +0.00692167
        wl, wm, ws = -0.0041960863, -0.7034186147, +1.7076147010
    S = k0 + k1 * a + k2 * b + k3 * a * a + k4 * a * b
    k_l = +0.3963377774 * a + 0.2158037573 * b
    k_m = -0.1055613458 * a - 0.0638541728 * b
    k_s = -0.0894841775 * a - 1.2914855480 * b
    l_ = 1.0 + S * k_l
    m_ = 1.0 + S * k_m
    s_ = 1.0 + S * k_s
    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_
    l_dS = 3.0 * k_l * l_ * l_
    m_dS = 3.0 * k_m * m_ * m_
    s_dS = 3.0 * k_s * s_ * s_
    l_dS2 = 6.0 * k_l * k_l * l_
    m_dS2 = 6.0 * k_m * k_m * m_
    s_dS2 = 6.0 * k_s * k_s * s_
    f = wl * l + wm * m + ws * s
    f1 = wl * l_dS + wm * m_dS + ws * s_dS
    f2 = wl * l_dS2 + wm * m_dS2 + ws * s_dS2
    return S - f * f1 / (f1 * f1 - 0.5 * f * f2)


def _find_cusp(a, b):
    S_cusp = _compute_max_saturation(a, b)
    r, g, bl = _oklab_to_linear_srgb(1.0, S_cusp * a, S_cusp * b)
    L_cusp = _cbrt(1.0 / max(r, g, bl))
    return L_cusp, L_cusp * S_cusp


def _find_gamut_intersection(a, b, L1, C1, L0, cusp=None):
    if cusp is None:
        cusp = _find_cusp(a, b)
    cL, cC = cusp
    if ((L1 - L0) * cC - (cL - L0) * C1) <= 0.0:
        return cC * L0 / (C1 * cL + cC * (L0 - L1))
    t = cC * (L0 - 1.0) / (C1 * (cL - 1.0) + cC * (L0 - L1))
    dL = L1 - L0
    dC = C1
    k_l = +0.3963377774 * a + 0.2158037573 * b
    k_m = -0.1055613458 * a - 0.0638541728 * b
    k_s = -0.0894841775 * a - 1.2914855480 * b
    l_dt = dL + dC * k_l
    m_dt = dL + dC * k_m
    s_dt = dL + dC * k_s
    L = L0 * (1.0 - t) + t * L1
    C = t * C1
    l_ = L + C * k_l
    m_ = L + C * k_m
    s_ = L + C * k_s
    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_
    ldt = 3 * l_dt * l_ * l_
    mdt = 3 * m_dt * m_ * m_
    sdt = 3 * s_dt * s_ * s_
    ldt2 = 6 * l_dt * l_dt * l_
    mdt2 = 6 * m_dt * m_dt * m_
    sdt2 = 6 * s_dt * s_dt * s_
    r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s - 1
    r1 = 4.0767416621 * ldt - 3.3077115913 * mdt + 0.2309699292 * sdt
    r2 = 4.0767416621 * ldt2 - 3.3077115913 * mdt2 + 0.2309699292 * sdt2
    u_r = r1 / (r1 * r1 - 0.5 * r * r2)
    t_r = -r * u_r
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s - 1
    g1 = -1.2684380046 * ldt + 2.6097574011 * mdt - 0.3413193965 * sdt
    g2 = -1.2684380046 * ldt2 + 2.6097574011 * mdt2 - 0.3413193965 * sdt2
    u_g = g1 / (g1 * g1 - 0.5 * g * g2)
    t_g = -g * u_g
    bb = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s - 1
    b1 = -0.0041960863 * ldt - 0.7034186147 * mdt + 1.7076147010 * sdt
    b2 = -0.0041960863 * ldt2 - 0.7034186147 * mdt2 + 1.7076147010 * sdt2
    u_b = b1 / (b1 * b1 - 0.5 * bb * b2)
    t_b = -bb * u_b
    big = 3.4028234663852886e38
    t_r = t_r if u_r >= 0.0 else big
    t_g = t_g if u_g >= 0.0 else big
    t_b = t_b if u_b >= 0.0 else big
    return t + min(t_r, min(t_g, t_b))


def _toe(x):
    k1 = 0.206
    k2 = 0.03
    k3 = (1.0 + k1) / (1.0 + k2)
    return 0.5 * (k3 * x - k1 + _m.sqrt((k3 * x - k1) * (k3 * x - k1) + 4 * k2 * k3 * x))


def _toe_inv(x):
    k1 = 0.206
    k2 = 0.03
    k3 = (1.0 + k1) / (1.0 + k2)
    return (x * x + k1 * x) / (k3 * (x + k2))


def _get_st_mid(a_, b_):
    S = 0.11516993 + 1.0 / (+7.44778970 + 4.15901240 * b_
                            + a_ * (-2.19557347 + 1.75198401 * b_
                                    + a_ * (-2.13704948 - 10.02301043 * b_
                                            + a_ * (-4.24894561 + 5.38770819 * b_ + 4.69891013 * a_))))
    T = 0.11239642 + 1.0 / (+1.61320320 - 0.68124379 * b_
                            + a_ * (+0.40370612 + 0.90148123 * b_
                                    + a_ * (-0.27087943 + 0.61223990 * b_
                                            + a_ * (+0.00299215 - 0.45399568 * b_ - 0.14661872 * a_))))
    return S, T


def _get_cs(L, a_, b_):
    cusp = _find_cusp(a_, b_)
    C_max = _find_gamut_intersection(a_, b_, L, 1.0, L, cusp)
    S_max = cusp[1] / cusp[0]
    T_max = cusp[1] / (1.0 - cusp[0])
    k = C_max / min(L * S_max, (1.0 - L) * T_max)
    S_mid, T_mid = _get_st_mid(a_, b_)
    C_a = L * S_mid
    C_b = (1.0 - L) * T_mid
    C_mid = 0.9 * k * _m.sqrt(_m.sqrt(1.0 / (1.0 / (C_a * C_a * C_a * C_a) + 1.0 / (C_b * C_b * C_b * C_b))))
    C_a = L * 0.4
    C_b = (1.0 - L) * 0.8
    C_0 = _m.sqrt(1.0 / (1.0 / (C_a * C_a) + 1.0 / (C_b * C_b)))
    return C_0, C_mid, C_max


def _okhsl_to_srgb(h, s, l):
    if l == 1.0:
        return 1.0, 1.0, 1.0
    if l == 0.0:
        return 0.0, 0.0, 0.0
    a_ = _m.cos(2.0 * PI * h)
    b_ = _m.sin(2.0 * PI * h)
    L = _toe_inv(l)
    C_0, C_mid, C_max = _get_cs(L, a_, b_)
    mid = 0.8
    mid_inv = 1.25
    if s < mid:
        t = mid_inv * s
        k_1 = mid * C_0
        k_2 = 1.0 - k_1 / C_mid
        C = t * k_1 / (1.0 - k_2 * t)
    else:
        t = (s - mid) / (1 - mid)
        k_0 = C_mid
        k_1 = (1.0 - mid) * C_mid * C_mid * mid_inv * mid_inv / C_0
        k_2 = 1.0 - k_1 / (C_max - C_mid)
        C = k_0 + t * k_1 / (1.0 - k_2 * t)
    r, g, b = _oklab_to_linear_srgb(L, C * a_, C * b_)
    return _srgb_tf(r), _srgb_tf(g), _srgb_tf(b)


def _srgb_to_okhsl(r, g, b):
    if r == 0.0 and g == 0.0 and b == 0.0:
        return 0.0, 0.0, 0.0
    L, la, lb = _linear_srgb_to_oklab(_srgb_tf_inv(r), _srgb_tf_inv(g), _srgb_tf_inv(b))
    C = _m.sqrt(la * la + lb * lb)
    if C == 0.0:
        return NAN, NAN, _toe(L)
    a_ = la / C
    b_ = lb / C
    h = 0.5 + 0.5 * _m.atan2(-lb, -la) / PI
    C_0, C_mid, C_max = _get_cs(L, a_, b_)
    mid = 0.8
    mid_inv = 1.25
    if C < C_mid:
        k_1 = mid * C_0
        k_2 = 1.0 - k_1 / C_mid
        t = C / (k_1 + k_2 * C)
        s = t * mid
    else:
        k_0 = C_mid
        k_1 = (1.0 - mid) * C_mid * C_mid * mid_inv * mid_inv / C_0
        k_2 = 1.0 - k_1 / (C_max - C_mid)
        t = (C - k_0) / (k_1 + k_2 * (C - k_0))
        s = mid + (1.0 - mid) * t
    return h, s, _toe(L)


# ---------------------------------------------------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------------------------------------------------
for _n, _c in _NAMED:
    setattr(Color, _n, Color.hex(_c))
del _n, _c
VALUE_CLASSES.append(Color)

from . import config as _config  # noqa: E402

if _config.float32:
    _v.enable_float32()

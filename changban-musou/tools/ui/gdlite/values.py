"""Godot-like value types for gdlite: Vector2, Vector2i, Vector3, Color, Rect2, Rect2i, Transform2D and the packed arrays.

Value types are small mutable Python classes. The translator copies them where Godot copies them
(assignment from a name or attribute, return, loop variables, mutated parameters), see translate.py.
"""
import math

INF = math.inf
NAN = math.nan


class _Const:
    """Class level constant that returns a fresh object on every access (so that Vector2.ZERO can never be changed)."""
    __slots__ = ("f",)

    def __init__(self, f):
        self.f = f

    def __get__(self, obj, cls):
        return self.f()


def fmt_float(x):
    """Godot String::num: up to 14 significant digits, trailing zeros trimmed (1.0 -> "1")."""
    if x != x:
        return "nan"
    if x in (INF, -INF):
        return "inf" if x > 0 else "-inf"
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    a = abs(x)
    dec = 14 - int(math.floor(math.log10(a))) if a > 0 else 14
    dec = max(0, min(dec, 40))
    s = "%.*f" % (dec, x)
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s or "0"


def fdiv(a, b):
    try:
        return a / b
    except ZeroDivisionError:
        if a == 0 or a != a:
            return NAN
        return INF if a > 0 else -INF


def _isnum(o):
    return o.__class__ is float or o.__class__ is int


class Vector2:
    __slots__ = ("x", "y")
    _g_vt = True

    def __init__(self, x=0.0, y=0.0):
        if isinstance(x, (Vector2, Vector2i)):
            self.x = float(x.x)
            self.y = float(x.y)
        else:
            self.x = float(x)
            self.y = float(y)

    ZERO = _Const(lambda: Vector2(0, 0))
    ONE = _Const(lambda: Vector2(1, 1))
    INF = _Const(lambda: Vector2(math.inf, math.inf))
    LEFT = _Const(lambda: Vector2(-1, 0))
    RIGHT = _Const(lambda: Vector2(1, 0))
    UP = _Const(lambda: Vector2(0, -1))
    DOWN = _Const(lambda: Vector2(0, 1))
    AXIS_X = 0
    AXIS_Y = 1

    def copy(self):
        return Vector2(self.x, self.y)

    @staticmethod
    def from_angle(a):
        return Vector2(math.cos(a), math.sin(a))

    def __add__(s, o):
        return Vector2(s.x + o.x, s.y + o.y)

    def __sub__(s, o):
        return Vector2(s.x - o.x, s.y - o.y)

    def __mul__(s, o):
        if _isnum(o):
            return Vector2(s.x * o, s.y * o)
        return Vector2(s.x * o.x, s.y * o.y)

    __rmul__ = __mul__

    def __truediv__(s, o):
        if _isnum(o):
            return Vector2(fdiv(s.x, o), fdiv(s.y, o))
        return Vector2(fdiv(s.x, o.x), fdiv(s.y, o.y))

    def __neg__(s):
        return Vector2(-s.x, -s.y)

    def __pos__(s):
        return s.copy()

    def __eq__(s, o):
        return isinstance(o, Vector2) and s.x == o.x and s.y == o.y

    def __ne__(s, o):
        return not s.__eq__(o)

    def __lt__(s, o):
        return (s.x, s.y) < (o.x, o.y)

    def __le__(s, o):
        return (s.x, s.y) <= (o.x, o.y)

    def __gt__(s, o):
        return (s.x, s.y) > (o.x, o.y)

    def __ge__(s, o):
        return (s.x, s.y) >= (o.x, o.y)

    def __hash__(s):
        return hash((s.x, s.y))

    def __bool__(s):
        return s.x != 0.0 or s.y != 0.0

    def __getitem__(s, i):
        return (s.x, s.y)[i]

    def __setitem__(s, i, v):
        if i == 0:
            s.x = float(v)
        else:
            s.y = float(v)

    def __str__(s):
        return "(%s, %s)" % (fmt_float(s.x), fmt_float(s.y))

    __repr__ = __str__

    def length(s):
        return math.hypot(s.x, s.y)

    def length_squared(s):
        return s.x * s.x + s.y * s.y

    def normalized(s):
        l = s.length()
        return Vector2(s.x / l, s.y / l) if l > 0 else Vector2(0, 0)

    def normalize(s):
        v = s.normalized()
        s.x, s.y = v.x, v.y

    def is_normalized(s):
        return abs(s.length_squared() - 1.0) < 1e-5

    def dot(s, o):
        return s.x * o.x + s.y * o.y

    def cross(s, o):
        return s.x * o.y - s.y * o.x

    def distance_to(s, o):
        return math.hypot(s.x - o.x, s.y - o.y)

    def distance_squared_to(s, o):
        return (s.x - o.x) ** 2 + (s.y - o.y) ** 2

    def direction_to(s, o):
        return (o - s).normalized()

    def angle(s):
        return math.atan2(s.y, s.x)

    def angle_to(s, o):
        return math.atan2(s.cross(o), s.dot(o))

    def angle_to_point(s, o):
        return math.atan2(s.y - o.y, s.x - o.x)

    def lerp(s, to, w):
        return Vector2(s.x + (to.x - s.x) * w, s.y + (to.y - s.y) * w)

    def floor(s):
        return Vector2(math.floor(s.x), math.floor(s.y))

    def ceil(s):
        return Vector2(math.ceil(s.x), math.ceil(s.y))

    def round(s):
        return Vector2(_round(s.x), _round(s.y))

    def abs(s):
        return Vector2(abs(s.x), abs(s.y))

    def sign(s):
        return Vector2(_sign(s.x), _sign(s.y))

    def clamp(s, lo, hi):
        return Vector2(min(max(s.x, lo.x), hi.x), min(max(s.y, lo.y), hi.y))

    def clampf(s, lo, hi):
        return Vector2(min(max(s.x, lo), hi), min(max(s.y, lo), hi))

    def snapped(s, step):
        return Vector2(_snap(s.x, step.x), _snap(s.y, step.y))

    def snappedf(s, step):
        return Vector2(_snap(s.x, step), _snap(s.y, step))

    def rotated(s, a):
        c, n = math.cos(a), math.sin(a)
        return Vector2(s.x * c - s.y * n, s.x * n + s.y * c)

    def orthogonal(s):
        return Vector2(s.y, -s.x)

    def limit_length(s, m=1.0):
        l = s.length()
        return s * (m / l) if l > m and l > 0 else s.copy()

    def move_toward(s, to, d):
        v = to - s
        l = v.length()
        if l <= d or l < 1e-12:
            return to.copy()
        return s + v / l * d

    def project(s, b):
        return b * (s.dot(b) / b.length_squared())

    def slide(s, n):
        return s - n * s.dot(n)

    def reflect(s, n):
        return n * (2.0 * n.dot(s)) - s

    def bounce(s, n):
        return -s.reflect(n)

    def aspect(s):
        return s.x / s.y

    def is_zero_approx(s):
        return abs(s.x) < 1e-5 and abs(s.y) < 1e-5

    def is_equal_approx(s, o):
        return abs(s.x - o.x) < 1e-5 and abs(s.y - o.y) < 1e-5

    def min_axis_index(s):
        return 0 if s.x < s.y else 1

    def max_axis_index(s):
        return 0 if s.x >= s.y else 1

    def get(s, i):
        return s[i]


class Vector2i:
    __slots__ = ("x", "y")
    _g_vt = True

    def __init__(self, x=0, y=0):
        if isinstance(x, (Vector2, Vector2i)):
            self.x = int(x.x)
            self.y = int(x.y)
        else:
            self.x = int(x)
            self.y = int(y)

    ZERO = _Const(lambda: Vector2i(0, 0))
    ONE = _Const(lambda: Vector2i(1, 1))
    LEFT = _Const(lambda: Vector2i(-1, 0))
    RIGHT = _Const(lambda: Vector2i(1, 0))
    UP = _Const(lambda: Vector2i(0, -1))
    DOWN = _Const(lambda: Vector2i(0, 1))

    def copy(self):
        return Vector2i(self.x, self.y)

    def __add__(s, o):
        return Vector2i(s.x + o.x, s.y + o.y)

    def __sub__(s, o):
        return Vector2i(s.x - o.x, s.y - o.y)

    def __mul__(s, o):
        if _isnum(o):
            return Vector2i(int(s.x * o), int(s.y * o))
        return Vector2i(s.x * o.x, s.y * o.y)

    __rmul__ = __mul__

    def __truediv__(s, o):
        if _isnum(o):
            return Vector2i(_idiv(s.x, o), _idiv(s.y, o))
        return Vector2i(_idiv(s.x, o.x), _idiv(s.y, o.y))

    def __mod__(s, o):
        if _isnum(o):
            return Vector2i(math.fmod(s.x, o), math.fmod(s.y, o))
        return Vector2i(math.fmod(s.x, o.x), math.fmod(s.y, o.y))

    def __neg__(s):
        return Vector2i(-s.x, -s.y)

    def __eq__(s, o):
        return isinstance(o, Vector2i) and s.x == o.x and s.y == o.y

    def __ne__(s, o):
        return not s.__eq__(o)

    def __hash__(s):
        return hash((s.x, s.y))

    def __bool__(s):
        return s.x != 0 or s.y != 0

    def __getitem__(s, i):
        return (s.x, s.y)[i]

    def __setitem__(s, i, v):
        if i == 0:
            s.x = int(v)
        else:
            s.y = int(v)

    def __str__(s):
        return "(%d, %d)" % (s.x, s.y)

    __repr__ = __str__

    def length(s):
        return math.hypot(s.x, s.y)

    def length_squared(s):
        return s.x * s.x + s.y * s.y

    def abs(s):
        return Vector2i(abs(s.x), abs(s.y))

    def sign(s):
        return Vector2i(_sign(s.x), _sign(s.y))

    def clamp(s, lo, hi):
        return Vector2i(min(max(s.x, lo.x), hi.x), min(max(s.y, lo.y), hi.y))

    def distance_to(s, o):
        return math.hypot(s.x - o.x, s.y - o.y)

    def aspect(s):
        return s.x / s.y


class Vector3:
    __slots__ = ("x", "y", "z")
    _g_vt = True

    def __init__(self, x=0.0, y=0.0, z=0.0):
        if isinstance(x, Vector3):
            self.x, self.y, self.z = x.x, x.y, x.z
        else:
            self.x = float(x)
            self.y = float(y)
            self.z = float(z)

    ZERO = _Const(lambda: Vector3(0, 0, 0))
    ONE = _Const(lambda: Vector3(1, 1, 1))
    UP = _Const(lambda: Vector3(0, 1, 0))
    DOWN = _Const(lambda: Vector3(0, -1, 0))
    LEFT = _Const(lambda: Vector3(-1, 0, 0))
    RIGHT = _Const(lambda: Vector3(1, 0, 0))
    FORWARD = _Const(lambda: Vector3(0, 0, -1))
    BACK = _Const(lambda: Vector3(0, 0, 1))

    def copy(self):
        return Vector3(self.x, self.y, self.z)

    def __add__(s, o):
        return Vector3(s.x + o.x, s.y + o.y, s.z + o.z)

    def __sub__(s, o):
        return Vector3(s.x - o.x, s.y - o.y, s.z - o.z)

    def __mul__(s, o):
        if _isnum(o):
            return Vector3(s.x * o, s.y * o, s.z * o)
        return Vector3(s.x * o.x, s.y * o.y, s.z * o.z)

    __rmul__ = __mul__

    def __truediv__(s, o):
        if _isnum(o):
            return Vector3(fdiv(s.x, o), fdiv(s.y, o), fdiv(s.z, o))
        return Vector3(fdiv(s.x, o.x), fdiv(s.y, o.y), fdiv(s.z, o.z))

    def __neg__(s):
        return Vector3(-s.x, -s.y, -s.z)

    def __eq__(s, o):
        return isinstance(o, Vector3) and s.x == o.x and s.y == o.y and s.z == o.z

    def __ne__(s, o):
        return not s.__eq__(o)

    def __hash__(s):
        return hash((s.x, s.y, s.z))

    def __bool__(s):
        return bool(s.x or s.y or s.z)

    def __getitem__(s, i):
        return (s.x, s.y, s.z)[i]

    def __str__(s):
        return "(%s, %s, %s)" % (fmt_float(s.x), fmt_float(s.y), fmt_float(s.z))

    __repr__ = __str__

    def length(s):
        return math.sqrt(s.x * s.x + s.y * s.y + s.z * s.z)

    def length_squared(s):
        return s.x * s.x + s.y * s.y + s.z * s.z

    def normalized(s):
        l = s.length()
        return Vector3(s.x / l, s.y / l, s.z / l) if l > 0 else Vector3()

    def dot(s, o):
        return s.x * o.x + s.y * o.y + s.z * o.z

    def cross(s, o):
        return Vector3(s.y * o.z - s.z * o.y, s.z * o.x - s.x * o.z, s.x * o.y - s.y * o.x)

    def distance_to(s, o):
        return (s - o).length()

    def distance_squared_to(s, o):
        return (s - o).length_squared()

    def direction_to(s, o):
        return (o - s).normalized()

    def lerp(s, to, w):
        return Vector3(s.x + (to.x - s.x) * w, s.y + (to.y - s.y) * w, s.z + (to.z - s.z) * w)

    def abs(s):
        return Vector3(abs(s.x), abs(s.y), abs(s.z))

    def floor(s):
        return Vector3(math.floor(s.x), math.floor(s.y), math.floor(s.z))

    def is_zero_approx(s):
        return s.length_squared() < 1e-10

    def limit_length(s, m=1.0):
        l = s.length()
        return s * (m / l) if l > m and l > 0 else s.copy()


class Rect2:
    __slots__ = ("position", "size")
    _g_vt = True

    def __init__(self, a=None, b=None, c=None, d=None):
        if a is None:
            self.position = Vector2()
            self.size = Vector2()
        elif isinstance(a, (Rect2, Rect2i)):
            self.position = Vector2(a.position)
            self.size = Vector2(a.size)
        elif isinstance(a, (Vector2, Vector2i)):
            self.position = Vector2(a)
            self.size = Vector2(b)
        else:
            self.position = Vector2(a, b)
            self.size = Vector2(c, d)

    def copy(self):
        return Rect2(self.position, self.size)

    @property
    def end(s):
        return Vector2(s.position.x + s.size.x, s.position.y + s.size.y)

    @end.setter
    def end(s, v):
        s.size = Vector2(v.x - s.position.x, v.y - s.position.y)

    def __eq__(s, o):
        return isinstance(o, Rect2) and s.position == o.position and s.size == o.size

    def __ne__(s, o):
        return not s.__eq__(o)

    def __hash__(s):
        return hash((s.position.x, s.position.y, s.size.x, s.size.y))

    def __bool__(s):
        return bool(s.position) or bool(s.size)

    def __str__(s):
        return "[P: %s, S: %s]" % (s.position, s.size)

    __repr__ = __str__

    def get_center(s):
        return Vector2(s.position.x + s.size.x * 0.5, s.position.y + s.size.y * 0.5)

    def get_area(s):
        return s.size.x * s.size.y

    def has_area(s):
        return s.size.x > 0 and s.size.y > 0

    def has_point(s, p):
        return (p.x >= s.position.x and p.y >= s.position.y
                and p.x < s.position.x + s.size.x and p.y < s.position.y + s.size.y)

    def grow(s, by):
        return Rect2(s.position.x - by, s.position.y - by, s.size.x + by * 2, s.size.y + by * 2)

    def grow_individual(s, l, t, r, b):
        return Rect2(s.position.x - l, s.position.y - t, s.size.x + l + r, s.size.y + t + b)

    def grow_side(s, side, amount):
        l = amount if side == 0 else 0
        t = amount if side == 1 else 0
        r = amount if side == 2 else 0
        b = amount if side == 3 else 0
        return s.grow_individual(l, t, r, b)

    def abs(s):
        x, y, w, h = s.position.x, s.position.y, s.size.x, s.size.y
        return Rect2(x + min(w, 0), y + min(h, 0), abs(w), abs(h))

    def intersects(s, o, include_borders=False):
        if include_borders:
            return (s.position.x <= o.position.x + o.size.x and s.position.x + s.size.x >= o.position.x
                    and s.position.y <= o.position.y + o.size.y and s.position.y + s.size.y >= o.position.y)
        return (s.position.x < o.position.x + o.size.x and s.position.x + s.size.x > o.position.x
                and s.position.y < o.position.y + o.size.y and s.position.y + s.size.y > o.position.y)

    def intersection(s, o):
        if not s.intersects(o):
            return Rect2()
        x0 = max(s.position.x, o.position.x)
        y0 = max(s.position.y, o.position.y)
        x1 = min(s.position.x + s.size.x, o.position.x + o.size.x)
        y1 = min(s.position.y + s.size.y, o.position.y + o.size.y)
        return Rect2(x0, y0, x1 - x0, y1 - y0)

    def merge(s, o):
        x0 = min(s.position.x, o.position.x)
        y0 = min(s.position.y, o.position.y)
        x1 = max(s.position.x + s.size.x, o.position.x + o.size.x)
        y1 = max(s.position.y + s.size.y, o.position.y + o.size.y)
        return Rect2(x0, y0, x1 - x0, y1 - y0)

    def expand(s, p):
        x0 = min(s.position.x, p.x)
        y0 = min(s.position.y, p.y)
        x1 = max(s.position.x + s.size.x, p.x)
        y1 = max(s.position.y + s.size.y, p.y)
        return Rect2(x0, y0, x1 - x0, y1 - y0)

    def encloses(s, o):
        return (o.position.x >= s.position.x and o.position.y >= s.position.y
                and o.position.x + o.size.x <= s.position.x + s.size.x
                and o.position.y + o.size.y <= s.position.y + s.size.y)

    def is_equal_approx(s, o):
        return s.position.is_equal_approx(o.position) and s.size.is_equal_approx(o.size)


class Rect2i:
    __slots__ = ("position", "size")
    _g_vt = True

    def __init__(self, a=None, b=None, c=None, d=None):
        if a is None:
            self.position = Vector2i()
            self.size = Vector2i()
        elif isinstance(a, (Rect2, Rect2i)):
            self.position = Vector2i(a.position)
            self.size = Vector2i(a.size)
        elif isinstance(a, (Vector2, Vector2i)):
            self.position = Vector2i(a)
            self.size = Vector2i(b)
        else:
            self.position = Vector2i(a, b)
            self.size = Vector2i(c, d)

    def copy(self):
        return Rect2i(self.position, self.size)

    @property
    def end(s):
        return Vector2i(s.position.x + s.size.x, s.position.y + s.size.y)

    def __eq__(s, o):
        return isinstance(o, Rect2i) and s.position == o.position and s.size == o.size

    def __ne__(s, o):
        return not s.__eq__(o)

    def __hash__(s):
        return hash((s.position.x, s.position.y, s.size.x, s.size.y))

    def __str__(s):
        return "[P: %s, S: %s]" % (s.position, s.size)

    __repr__ = __str__

    def get_center(s):
        return Vector2i(s.position.x + s.size.x // 2, s.position.y + s.size.y // 2)

    def get_area(s):
        return s.size.x * s.size.y

    def has_point(s, p):
        return (p.x >= s.position.x and p.y >= s.position.y
                and p.x < s.position.x + s.size.x and p.y < s.position.y + s.size.y)

    def grow(s, by):
        return Rect2i(s.position.x - by, s.position.y - by, s.size.x + by * 2, s.size.y + by * 2)


_NAMED = {
    "white": (1, 1, 1), "black": (0, 0, 0), "red": (1, 0, 0), "green": (0, 1, 0), "blue": (0, 0, 1),
    "yellow": (1, 1, 0), "cyan": (0, 1, 1), "magenta": (1, 0, 1), "gray": (0.745, 0.745, 0.745),
    "grey": (0.745, 0.745, 0.745), "orange": (1, 0.647, 0), "purple": (0.627, 0.125, 0.941), "pink": (1, 0.753, 0.796),
    "brown": (0.647, 0.165, 0.165), "gold": (1, 0.843, 0), "silver": (0.753, 0.753, 0.753),
    "dark_gray": (0.663, 0.663, 0.663), "light_gray": (0.827, 0.827, 0.827), "dark_red": (0.545, 0, 0),
    "dark_green": (0, 0.392, 0), "dark_blue": (0, 0, 0.545), "light_blue": (0.678, 0.847, 0.902),
    "crimson": (0.863, 0.078, 0.235), "tan": (0.824, 0.706, 0.549), "beige": (0.961, 0.961, 0.863),
    "ivory": (1, 1, 0.941), "navy_blue": (0, 0, 0.502), "forest_green": (0.133, 0.545, 0.133),
    "firebrick": (0.698, 0.133, 0.133), "salmon": (0.98, 0.502, 0.447), "maroon": (0.69, 0.188, 0.376),
    "transparent": (1, 1, 1, 0), "wheat": (0.961, 0.871, 0.702), "sky_blue": (0.529, 0.808, 0.922),
    "dim_gray": (0.412, 0.412, 0.412), "coral": (1, 0.498, 0.314), "khaki": (0.941, 0.902, 0.549),
}


class Color:
    __slots__ = ("r", "g", "b", "a")
    _g_vt = True

    def __init__(self, r=0.0, g=None, b=None, a=1.0):
        if isinstance(r, Color):
            self.r, self.g, self.b = r.r, r.g, r.b
            self.a = r.a if g is None else float(g)
        elif isinstance(r, str):
            c = Color.html(r) if r.lstrip("#").replace(" ", "").isalnum() and _is_hex(r) else Color._named(r)
            self.r, self.g, self.b, self.a = c.r, c.g, c.b, (c.a if g is None else float(g))
        elif g is None:
            self.r = self.g = self.b = 0.0
            self.a = 1.0
        else:
            self.r, self.g, self.b, self.a = float(r), float(g), float(b), float(a)

    WHITE = _Const(lambda: Color(1, 1, 1))
    BLACK = _Const(lambda: Color(0, 0, 0))
    RED = _Const(lambda: Color(1, 0, 0))
    GREEN = _Const(lambda: Color(0, 1, 0))
    BLUE = _Const(lambda: Color(0, 0, 1))
    YELLOW = _Const(lambda: Color(1, 1, 0))
    CYAN = _Const(lambda: Color(0, 1, 1))
    MAGENTA = _Const(lambda: Color(1, 0, 1))
    ORANGE = _Const(lambda: Color(1, 0.647, 0))
    GRAY = _Const(lambda: Color(0.745, 0.745, 0.745))
    GOLD = _Const(lambda: Color(1, 0.843, 0))
    TRANSPARENT = _Const(lambda: Color(1, 1, 1, 0))
    DARK_GRAY = _Const(lambda: Color(0.663, 0.663, 0.663))
    LIGHT_GRAY = _Const(lambda: Color(0.827, 0.827, 0.827))

    def copy(self):
        return Color(self.r, self.g, self.b, self.a)

    @staticmethod
    def _named(name):
        k = name.strip().lower().replace(" ", "_")
        v = _NAMED.get(k)
        if v is None:
            return Color(0, 0, 0, 1)
        return Color(*(v + (1.0,) if len(v) == 3 else v))

    @staticmethod
    def html(s):
        h = s.strip().lstrip("#")
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            h += "ff"
        if len(h) != 8 or not _is_hex(h):
            return Color(0, 0, 0, 1)
        v = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4, 6)]
        return Color(*v)

    @staticmethod
    def hex(v):
        return Color(((v >> 24) & 255) / 255.0, ((v >> 16) & 255) / 255.0, ((v >> 8) & 255) / 255.0, (v & 255) / 255.0)

    @staticmethod
    def from_string(s, default):
        return Color.html(s) if _is_hex(s) else default

    @staticmethod
    def from_hsv(h, s, v, a=1.0):
        h = (h % 1.0) * 6.0
        i = int(h)
        f = h - i
        p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
        r, g, b = [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i % 6]
        return Color(r, g, b, a)

    @property
    def h(s):
        mx, mn = max(s.r, s.g, s.b), min(s.r, s.g, s.b)
        d = mx - mn
        if d == 0:
            return 0.0
        if mx == s.r:
            h = ((s.g - s.b) / d) % 6
        elif mx == s.g:
            h = (s.b - s.r) / d + 2
        else:
            h = (s.r - s.g) / d + 4
        return h / 6.0

    @property
    def s(s):
        mx = max(s.r, s.g, s.b)
        return 0.0 if mx == 0 else (mx - min(s.r, s.g, s.b)) / mx

    @property
    def v(s):
        return max(s.r, s.g, s.b)

    @property
    def r8(s):
        return int(round(s.r * 255))

    @property
    def g8(s):
        return int(round(s.g * 255))

    @property
    def b8(s):
        return int(round(s.b * 255))

    @property
    def a8(s):
        return int(round(s.a * 255))

    def __add__(s, o):
        return Color(s.r + o.r, s.g + o.g, s.b + o.b, s.a + o.a)

    def __sub__(s, o):
        return Color(s.r - o.r, s.g - o.g, s.b - o.b, s.a - o.a)

    def __mul__(s, o):
        if _isnum(o):
            return Color(s.r * o, s.g * o, s.b * o, s.a * o)
        return Color(s.r * o.r, s.g * o.g, s.b * o.b, s.a * o.a)

    __rmul__ = __mul__

    def __truediv__(s, o):
        if _isnum(o):
            return Color(s.r / o, s.g / o, s.b / o, s.a / o)
        return Color(s.r / o.r, s.g / o.g, s.b / o.b, s.a / o.a)

    def __neg__(s):
        return Color(1 - s.r, 1 - s.g, 1 - s.b, 1 - s.a)

    def __eq__(s, o):
        return isinstance(o, Color) and s.r == o.r and s.g == o.g and s.b == o.b and s.a == o.a

    def __ne__(s, o):
        return not s.__eq__(o)

    def __hash__(s):
        return hash((s.r, s.g, s.b, s.a))

    def __bool__(s):
        return True

    def __getitem__(s, i):
        return (s.r, s.g, s.b, s.a)[i]

    def __str__(s):
        return "(%s, %s, %s, %s)" % (fmt_float(s.r), fmt_float(s.g), fmt_float(s.b), fmt_float(s.a))

    __repr__ = __str__

    def lerp(s, to, w):
        return Color(s.r + (to.r - s.r) * w, s.g + (to.g - s.g) * w, s.b + (to.b - s.b) * w, s.a + (to.a - s.a) * w)

    def lightened(s, amt):
        return Color(s.r + (1 - s.r) * amt, s.g + (1 - s.g) * amt, s.b + (1 - s.b) * amt, s.a)

    def darkened(s, amt):
        return Color(s.r * (1 - amt), s.g * (1 - amt), s.b * (1 - amt), s.a)

    def inverted(s):
        return Color(1 - s.r, 1 - s.g, 1 - s.b, s.a)

    def blend(s, over):
        sa = 1.0 - over.a
        a = s.a * sa + over.a
        if a == 0:
            return Color(0, 0, 0, 0)
        return Color((s.r * s.a * sa + over.r * over.a) / a, (s.g * s.a * sa + over.g * over.a) / a,
                     (s.b * s.a * sa + over.b * over.a) / a, a)

    def get_luminance(s):
        return 0.2126 * s.r + 0.7152 * s.g + 0.0722 * s.b

    def to_html(s, with_alpha=True):
        v = "%02x%02x%02x" % (s.r8, s.g8, s.b8)
        return v + ("%02x" % s.a8 if with_alpha else "")

    def to_rgba32(s):
        return (s.r8 << 24) | (s.g8 << 16) | (s.b8 << 8) | s.a8

    def srgb_to_linear(s):
        f = lambda c: c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        return Color(f(s.r), f(s.g), f(s.b), s.a)

    def linear_to_srgb(s):
        f = lambda c: c * 12.92 if c < 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055
        return Color(f(s.r), f(s.g), f(s.b), s.a)

    def is_equal_approx(s, o):
        return all(abs(a - b) < 1e-5 for a, b in zip((s.r, s.g, s.b, s.a), (o.r, o.g, o.b, o.a)))


def _is_hex(s):
    h = s.strip().lstrip("#")
    return len(h) in (3, 4, 6, 8) and all(c in "0123456789abcdefABCDEF" for c in h)


class Transform2D:
    """x and y are the basis columns, origin the translation."""
    __slots__ = ("x", "y", "origin")
    _g_vt = True

    def __init__(self, a=None, b=None, c=None, d=None):
        if a is None:
            self.x, self.y, self.origin = Vector2(1, 0), Vector2(0, 1), Vector2()
        elif isinstance(a, Vector2):
            self.x, self.y, self.origin = a.copy(), b.copy(), c.copy()
        elif d is None and isinstance(b, Vector2):  # (rotation, position)
            cs, sn = math.cos(a), math.sin(a)
            self.x, self.y, self.origin = Vector2(cs, sn), Vector2(-sn, cs), b.copy()
        else:  # (rotation, scale, skew, position)
            cs, sn = math.cos(a), math.sin(a)
            self.x = Vector2(cs * b.x, sn * b.x)
            self.y = Vector2(-sn * b.y, cs * b.y)
            self.origin = d.copy()

    IDENTITY = _Const(lambda: Transform2D())

    def copy(self):
        return Transform2D(self.x, self.y, self.origin)

    def xform(s, v):
        return Vector2(s.x.x * v.x + s.y.x * v.y + s.origin.x, s.x.y * v.x + s.y.y * v.y + s.origin.y)

    def basis_xform(s, v):
        return Vector2(s.x.x * v.x + s.y.x * v.y, s.x.y * v.x + s.y.y * v.y)

    def __mul__(s, o):
        if isinstance(o, Vector2):
            return s.xform(o)
        if isinstance(o, Transform2D):
            return Transform2D(s.basis_xform(o.x), s.basis_xform(o.y), s.xform(o.origin))
        if isinstance(o, Rect2):
            return Rect2(s.xform(o.position), s.basis_xform(o.size))
        return Transform2D(s.x * o, s.y * o, s.origin * o)

    def translated(s, v):
        return Transform2D(s.x, s.y, s.origin + s.basis_xform(v))

    def get_rotation(s):
        return math.atan2(s.x.y, s.x.x)

    def get_scale(s):
        return Vector2(s.x.length(), s.y.length())

    def __eq__(s, o):
        return isinstance(o, Transform2D) and s.x == o.x and s.y == o.y and s.origin == o.origin

    def __hash__(s):
        return hash((s.x, s.y, s.origin))

    def __str__(s):
        return "[X: %s, Y: %s, O: %s]" % (s.x, s.y, s.origin)

    __repr__ = __str__


# --------------------------------------------------------------- packed arrays (Python lists with a kind)

class PackedArrayBase(list):
    _g_kind = "Array"
    _g_conv = None

    def __init__(self, it=()):
        list.__init__(self, it)
        c = self._g_conv
        if c is not None:
            self[:] = [c(v) for v in self]


class PackedStringArray(PackedArrayBase):
    _g_kind = "PackedStringArray"


class PackedFloat32Array(PackedArrayBase):
    _g_kind = "PackedFloat32Array"
    _g_conv = float


class PackedFloat64Array(PackedArrayBase):
    _g_kind = "PackedFloat64Array"
    _g_conv = float


class PackedInt32Array(PackedArrayBase):
    _g_kind = "PackedInt32Array"
    _g_conv = int


class PackedInt64Array(PackedArrayBase):
    _g_kind = "PackedInt64Array"
    _g_conv = int


class PackedByteArray(PackedArrayBase):
    _g_kind = "PackedByteArray"
    _g_conv = int


class PackedVector2Array(PackedArrayBase):
    _g_kind = "PackedVector2Array"


class PackedVector3Array(PackedArrayBase):
    _g_kind = "PackedVector3Array"


class PackedColorArray(PackedArrayBase):
    _g_kind = "PackedColorArray"


PACKED_CLASSES = (PackedStringArray, PackedFloat32Array, PackedFloat64Array, PackedInt32Array, PackedInt64Array,
                  PackedByteArray, PackedVector2Array, PackedVector3Array, PackedColorArray)

VALUE_CLASSES = frozenset((Vector2, Vector2i, Vector3, Color, Rect2, Rect2i, Transform2D))


def cp(v):
    """Copy a value type, return everything else unchanged (Godot copies value types on assignment)."""
    return v.copy() if v.__class__ in VALUE_CLASSES else v


# --------------------------------------------------------------- small math helpers shared with rt.py

def _sign(x):
    return 1 if x > 0 else (-1 if x < 0 else 0)


def _round(x):
    """Godot round(): half away from zero."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def _snap(x, step):
    return math.floor(x / step + 0.5) * step if step != 0 else x


def _idiv(a, b):
    if b == 0:
        raise ZeroDivisionError("Division by zero error in operator '/'.")
    q = abs(int(a)) // abs(int(b))
    return q if (a >= 0) == (b >= 0) else -q

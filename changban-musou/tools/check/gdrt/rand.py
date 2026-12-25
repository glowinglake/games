"""gdrt.rand: exact port of Godot 4.8's RandomPCG (core/math/random_pcg.*, thirdparty/misc/pcg.cpp) and of the
global random functions (Math::randf etc. in core/math/math_funcs.*, VariantUtilityFunctions).

Notes taken from the source:
  * RandomNumberGenerator works in `real_t` = float32: `randf()` is `RandomPCG::randf()` (clz + ldexp construction),
    `randf_range`/`randfn` round every step to float32. The *global* `randf()` is a different function:
    `(float)rand() / (float)UINT32_MAX`, and the global `randf_range`/`randfn` use the double versions.
  * `randomize()` seeds from time unless `DETERMINISTIC` is true (then from a counter); gdsim may set it.
  * The default global generator starts from RandomPCG::DEFAULT_SEED; call `seed_global(n)` in tests.
"""
import math
import time

from .core import f32, sat_i64, i64, engine_error
from .errors import GDError

_M64 = 0xFFFFFFFFFFFFFFFF
_M32 = 0xFFFFFFFF
DEFAULT_SEED = 12047754176567800795
DEFAULT_INC = 1442695040888963407
_MULT = 6364136223846793005
CMP_EPSILON = 0.00001
TAU = 6.2831853071795864769252867666

DETERMINISTIC = False
_det_counter = [0]


def _clz32(x):
    return 32 - x.bit_length()


class RandomPCG:
    __slots__ = ("state", "inc", "current_seed", "current_inc")

    def __init__(self, seed=DEFAULT_SEED, inc=DEFAULT_INC):
        self.current_inc = inc & _M64
        self.state = 0
        self.inc = 1
        self.current_seed = 0
        self.seed(seed)

    def seed(self, seed):
        seed &= _M64
        self.current_seed = seed
        # pcg32_srandom_r(&pcg, seed, inc)
        self.state = 0
        self.inc = ((self.current_inc << 1) | 1) & _M64
        self.rand()
        self.state = (self.state + seed) & _M64
        self.rand()

    def get_seed(self):
        return self.current_seed

    def set_state(self, state):
        self.state = state & _M64

    def get_state(self):
        return self.state

    def randomize(self):
        if DETERMINISTIC:
            _det_counter[0] += 1
            self.seed(_det_counter[0] * 0x9E3779B97F4A7C15 + DEFAULT_INC)
            return
        t = int(time.time()) + int(time.perf_counter() * 1e6)
        self.seed((t * self.state + DEFAULT_INC) & _M64)

    def rand(self):
        """pcg32_random_r"""
        old = self.state
        self.state = (old * _MULT + (self.inc | 1)) & _M64
        xorshifted = (((old >> 18) ^ old) >> 27) & _M32
        rot = old >> 59
        return ((xorshifted >> rot) | (xorshifted << ((-rot) & 31))) & _M32

    def rand_bounded(self, bound):
        """pcg32_boundedrand_r"""
        threshold = ((-bound) & _M32) % bound
        while True:
            r = self.rand()
            if r >= threshold:
                return r % bound

    def randd(self):
        proto = self.rand()
        if proto == 0:
            return 0.0
        hi = self.rand()
        lo = self.rand()
        significand = ((hi << 32) | lo | 0x8000000000000001) & _M64
        return math.ldexp(float(significand), -64 - _clz32(proto))

    def randf(self):
        proto = self.rand()
        if proto == 0:
            return 0.0
        return math.ldexp(f32(float(self.rand() | 0x80000001)), -32 - _clz32(proto))

    def randfn_d(self, mean, deviation):
        temp = self.randd()
        if temp < CMP_EPSILON:
            temp += CMP_EPSILON
        r2 = self.randd()
        return mean + deviation * (math.cos(TAU * r2) * math.sqrt(-2.0 * math.log(temp)))

    def randfn_f(self, mean, deviation):
        mean = f32(mean)
        deviation = f32(deviation)
        temp = self.randf()
        if temp < CMP_EPSILON:
            temp = f32(temp + CMP_EPSILON)
        r2 = self.randf()
        c = f32(math.cos(f32(f32(TAU) * r2)))      # cosf
        lg = f32(math.log(temp))                    # logf (temp is a float)
        sq = math.sqrt(-2.0 * lg)                   # double
        return f32(mean + deviation * (c * sq))

    def random_d(self, a, b):
        return self.randd() * (b - a) + a

    def random_f(self, a, b):
        a = f32(a)
        b = f32(b)
        return f32(f32(self.randf() * f32(b - a)) + a)

    def random_i(self, a, b):
        if a == b:
            return a
        lo = min(a, b)
        hi = max(a, b)
        diff = (hi - lo) & _M32
        if diff == _M32:
            return self.rand() + lo
        return self.rand_bounded((diff + 1) & _M32) + lo

    def rand_weighted(self, weights):
        n = len(weights)
        if n == 0:
            return engine_error("Weights array is empty.", -1)
        total = 0.0
        ws = [f32(w) for w in weights]
        for i, w in enumerate(ws):
            if w < 0.0:
                return engine_error("Weight array contains the negative value %f at index %d." % (w, i), -1)
            total = f32(total + w)
        remaining = f32(self.randf() * total)
        for i, w in enumerate(ws):
            remaining = f32(remaining - w)
            if remaining < 0:
                return i
        for i in range(n - 1, -1, -1):
            if ws[i] > 0:
                return i
        return -1


class RandomNumberGenerator:
    """GDScript RandomNumberGenerator (RefCounted). `seed` and `state` are properties like in Godot."""
    _gd_class = "RandomNumberGenerator"

    def __init__(self):
        self._pcg = RandomPCG()
        self._pcg.randomize()

    def get_class(self):
        return "RandomNumberGenerator"

    def is_class(self, name):
        return name in ("RandomNumberGenerator", "RefCounted", "Object")

    # properties
    @property
    def seed(self):
        return i64(self._pcg.get_seed())

    @seed.setter
    def seed(self, v):
        self._pcg.seed(v)

    @property
    def state(self):
        return i64(self._pcg.get_state())

    @state.setter
    def state(self, v):
        self._pcg.set_state(v)

    def set_seed(self, v):
        self._pcg.seed(v)

    def get_seed(self):
        return self.seed

    def set_state(self, v):
        self._pcg.set_state(v)

    def get_state(self):
        return self.state

    def randomize(self):
        self._pcg.randomize()

    def randi(self):
        return self._pcg.rand()

    def randf(self):
        return self._pcg.randf()

    def randfn(self, mean=0.0, deviation=1.0):
        return self._pcg.randfn_f(mean, deviation)

    def randf_range(self, from_, to):
        return self._pcg.random_f(from_, to)

    def randi_range(self, from_, to):
        return self._pcg.random_i(_i32(from_), _i32(to))

    def rand_weighted(self, weights):
        return self._pcg.rand_weighted(weights)


def _i32(x):
    x &= _M32
    return x - 0x100000000 if x & 0x80000000 else x


# ----------------------------------------------------------------------------------------------------------------
# global functions (one shared generator)
# ----------------------------------------------------------------------------------------------------------------
_default = RandomPCG()


def seed_global(n):
    """Seed the generator behind the global randi()/randf()/... and Array.shuffle()/pick_random()."""
    _default.seed(n)


def global_generator():
    return _default


def seed(n):
    _default.seed(n)


def randomize():
    _default.randomize()


def randi():
    return _default.rand()


def randf():
    # Math::randf(): (float)rand() / (float)UINT32_MAX ; (float)UINT32_MAX == 2^32
    return f32(float(_default.rand())) / 4294967296.0


def randf_range(from_, to):
    return _default.random_d(float(from_), float(to))


def randi_range(from_, to):
    return _default.random_i(_i32(from_), _i32(to))


def randfn(mean=0.0, deviation=1.0):
    return _default.randfn_d(float(mean), float(deviation))


def rand_from_seed(seed_):
    rng = RandomPCG(seed_ & _M64)
    r = rng.rand()
    return [r, i64(rng.get_seed())]


def rand_below(n):
    """Uniform int in [0, n) from the global generator, as Array.shuffle / pick_random draw it (`Math::rand() % n`)."""
    return _default.rand() % n if n > 0 else 0

"""Tests for gdrt.rand. Sources: `ref:` the PCG32 reference demo output (pcg-c `check-pcg32.out`, seed 42 / sequence 54),
`doc:` @GlobalScope.xml (rand_from_seed example), `src:` random_pcg.h/.cpp, math_funcs.h, `hand:` derivation."""
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from gdrt import rand  # noqa: E402
from gdrt.core import f32  # noqa: E402


class TestPCG(unittest.TestCase):
    def test_reference_vector(self):  # ref: pcg32_srandom(42u, 54u) first six outputs
        r = rand.RandomPCG(42, 54)
        got = [r.rand() for _ in range(6)]
        self.assertEqual(got, [0xA15C02B7, 0x7B47F409, 0xBA1D3330, 0x83D2F293, 0xBFA4784B, 0xCBED606E])

    def test_rand_from_seed_doc(self):  # doc: rand_from_seed(4) -> [2879024997, 4]
        self.assertEqual(rand.rand_from_seed(4), [2879024997, 4])

    def test_seed_state_roundtrip(self):
        g = rand.RandomNumberGenerator()
        g.seed = 123
        a = [g.randi() for _ in range(5)]
        st = g.state
        b = [g.randi() for _ in range(5)]
        g.state = st
        c = [g.randi() for _ in range(5)]
        self.assertEqual(b, c)
        g.seed = 123
        self.assertEqual([g.randi() for _ in range(5)], a)
        self.assertEqual(g.seed, 123)

    def test_bounded(self):  # src pcg32_boundedrand_r
        r = rand.RandomPCG(7)
        vals = [r.rand_bounded(6) for _ in range(2000)]
        self.assertEqual(set(vals), {0, 1, 2, 3, 4, 5})
        self.assertEqual(rand.RandomPCG(9).random_i(5, 5), 5)
        self.assertEqual(rand.RandomPCG(9).random_i(3, 1) in (1, 2, 3), True)   # src: from > to swaps

    def test_default_seed_constants(self):  # src RandomPCG::DEFAULT_SEED, PCG_DEFAULT_INC_64
        self.assertEqual(rand.DEFAULT_SEED, 12047754176567800795)
        self.assertEqual(rand.DEFAULT_INC, 1442695040888963407)


class TestFloats(unittest.TestCase):
    def test_randf_construction(self):  # src RandomPCG::randf, replayed by hand on an independent stream
        a = rand.RandomPCG(11)
        b = rand.RandomPCG(11)
        for _ in range(200):
            proto = b.rand()
            want = 0.0 if proto == 0 else math.ldexp(f32(float(b.rand() | 0x80000001)), -32 - (32 - proto.bit_length()))
            self.assertEqual(a.randf(), want)

    def test_randd_construction(self):  # src RandomPCG::randd
        a = rand.RandomPCG(12)
        b = rand.RandomPCG(12)
        for _ in range(200):
            proto = b.rand()
            if proto == 0:
                want = 0.0
            else:
                hi = b.rand()
                lo = b.rand()
                want = math.ldexp(float(((hi << 32) | lo | 0x8000000000000001)), -64 - (32 - proto.bit_length()))
            self.assertEqual(a.randd(), want)

    def test_ranges_and_mean(self):
        g = rand.RandomNumberGenerator()
        g.seed = 5
        xs = [g.randf() for _ in range(20000)]
        self.assertTrue(all(0.0 <= x <= 1.0 for x in xs))
        self.assertAlmostEqual(sum(xs) / len(xs), 0.5, delta=0.01)
        self.assertTrue(all(x == f32(x) for x in xs[:100]))                  # RNG.randf is a float32
        ys = [g.randf_range(-2.0, 3.0) for _ in range(2000)]
        self.assertTrue(all(-2.0 <= y <= 3.0 for y in ys))
        zs = [g.randi_range(-3, 3) for _ in range(2000)]
        self.assertEqual(set(zs), set(range(-3, 4)))
        ns = [g.randfn(10.0, 2.0) for _ in range(20000)]
        mean = sum(ns) / len(ns)
        sd = math.sqrt(sum((n - mean) ** 2 for n in ns) / len(ns))
        self.assertAlmostEqual(mean, 10.0, delta=0.1)
        self.assertAlmostEqual(sd, 2.0, delta=0.1)

    def test_weighted(self):  # src rand_weighted
        g = rand.RandomNumberGenerator()
        g.seed = 1
        self.assertTrue(all(g.rand_weighted([0.0, 0.0, 1.0]) == 2 for _ in range(50)))
        picks = [g.rand_weighted([1.0, 3.0]) for _ in range(4000)]
        self.assertAlmostEqual(picks.count(1) / len(picks), 0.75, delta=0.03)


class TestGlobals(unittest.TestCase):
    def test_global_stream(self):  # src Math::seed + Math::rand share default_rand; randf = (float)rand / (float)UINT32_MAX
        rand.seed_global(5)
        ref = rand.RandomPCG(5)
        self.assertEqual(rand.randi(), ref.rand())
        self.assertEqual(rand.randf(), f32(float(ref.rand())) / 4294967296.0)
        self.assertEqual(rand.randf_range(1.0, 3.0), ref.randd() * (3.0 - 1.0) + 1.0)
        self.assertEqual(rand.randi_range(1, 6), ref.random_i(1, 6))
        rand.seed_global(5)
        a = [rand.randi() for _ in range(3)]
        rand.seed_global(5)
        self.assertEqual([rand.randi() for _ in range(3)], a)

    def test_deterministic_randomize(self):
        old = rand.DETERMINISTIC
        try:
            rand.DETERMINISTIC = True
            rand._det_counter[0] = 0
            g1 = rand.RandomNumberGenerator()
            s1 = g1.seed
            rand._det_counter[0] = 0
            g2 = rand.RandomNumberGenerator()
            self.assertEqual(s1, g2.seed)
        finally:
            rand.DETERMINISTIC = old


if __name__ == "__main__":
    unittest.main()

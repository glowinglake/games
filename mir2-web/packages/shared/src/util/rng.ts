// Seedable random number generator (spec section 6: one generator per server, so tests repeat).
// mulberry32: 32-bit state, period 2^32. Not for security.

export interface Rng {
  /** Float in [0, 1). */
  next(): number;
  /** Delphi Random(n): integer in 0..n-1; 0 when n <= 0. */
  random(n: number): number;
}

export function createRng(seed: number): Rng {
  let a = seed >>> 0;
  const next = (): number => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return {
    next,
    random: (n: number): number => (n <= 0 ? 0 : Math.floor(next() * n)),
  };
}

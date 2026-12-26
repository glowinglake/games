// Test helper: an Rng that returns scripted values, so formula tests can be derived by hand.
// random(n) takes the next value and checks that it is inside 0..n-1 (like Delphi Random(n)).
import type { Rng } from './rng';

export function scriptedRng(values: readonly number[]): Rng & { left(): number } {
  let i = 0;
  const take = (n: number): number => {
    if (i >= values.length) throw new Error(`scriptedRng: no value left for random(${n})`);
    const v = values[i++];
    if (n > 0 && (v < 0 || v >= n)) throw new Error(`scriptedRng: value ${v} is outside 0..${n - 1}`);
    return n <= 0 ? 0 : v;
  };
  return {
    next: () => take(1_000_000) / 1_000_000,
    random: take,
    left: () => values.length - i,
  };
}

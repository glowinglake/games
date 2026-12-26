import { describe, expect, it } from 'vitest';
import { createRng } from './rng';

describe('createRng', () => {
  it('gives the same sequence for the same seed', () => {
    const a = createRng(42);
    expect([0, 1, 2, 3, 4].map(() => a.random(100))).toEqual([60, 44, 85, 66, 17]);
    const b = createRng(42);
    expect(b.next()).toBeCloseTo(0.6011037519201636, 15);
  });

  it('random(n) stays in 0..n-1, like Delphi Random(n)', () => {
    const r = createRng(7);
    for (let i = 0; i < 1000; i++) {
      const v = r.random(3);
      expect(v === 0 || v === 1 || v === 2).toBe(true);
    }
    expect(r.random(1)).toBe(0);
    expect(r.random(0)).toBe(0);
  });
});

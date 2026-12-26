import { describe, expect, it } from 'vitest';
import { barWidth, hasHpOnlyOrb, orbTop } from './statusMath';

describe('status bar numbers (FState.pas:3776-3845)', () => {
  it('orbTop hides Round(h / max * (max - cur)) rows', () => {
    expect(orbTop(92, 19, 19)).toBe(0);
    expect(orbTop(92, 19, 0)).toBe(92);
    expect(orbTop(92, 19, 10)).toBe(44); // 43.57
  });

  it('barWidth shows Round(w / (max / cur)) columns', () => {
    expect(barWidth(76, 100, 15)).toBe(11); // 11.4
    expect(barWidth(76, 100, 0)).toBe(0);
    expect(barWidth(76, 100, 100)).toBe(76);
  });

  it('warriors below level 28 have the HP-only orb', () => {
    expect([hasHpOnlyOrb(0, 27), hasHpOnlyOrb(0, 28), hasHpOnlyOrb(1, 1)]).toEqual([true, false, false]);
  });
});

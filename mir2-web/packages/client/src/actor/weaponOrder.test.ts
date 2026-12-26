import { describe, expect, it } from 'vitest';
import { WEAPON_ORDER_FRAMES, weaponInFront } from './weaponOrder';

const pattern = (sex: number, from: number, n: number): string =>
  Array.from({ length: n }, (_, i) => (weaponInFront(sex, from + i) ? '1' : '0')).join('');

describe('weaponInFront (WORDER, Actor.pas:465-551)', () => {
  it('has 600 frames per sex', () => {
    expect(WEAPON_ORDER_FRAMES).toBe(600);
  });

  it('stand and walk: behind for dirs 0 and 4-7, in front for 1-3', () => {
    expect(pattern(0, 0, 4)).toBe('0000'); // stand dir 0
    expect(pattern(0, 8, 4)).toBe('1111'); // stand dir 1
    expect(pattern(0, 32, 4)).toBe('0000'); // stand dir 4
    expect(pattern(0, 64 + 16, 6)).toBe('111111'); // walk dir 2
    expect(pattern(0, 64 + 40, 6)).toBe('000000'); // walk dir 5
  });

  it('run dir 4 and 5, hit dir 0 and 3, and the male/female warmode difference', () => {
    expect(pattern(0, 128 + 32, 6)).toBe('001111');
    expect(pattern(0, 128 + 40, 6)).toBe('001110');
    expect(pattern(0, 200, 6)).toBe('111000');
    expect(pattern(0, 224, 6)).toBe('111111');
    expect(pattern(0, 192, 8)).toBe('01110000');
    expect(pattern(1, 192, 8)).toBe('11110000');
  });
});

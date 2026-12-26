import { describe, expect, it } from 'vitest';
import { bankersRound, hiByte, hiWord, loByte, loWord, makeLong, makeWord } from './delphi';

describe('bankersRound', () => {
  it('rounds x.5 to the even integer, like Delphi Round', () => {
    expect([0.5, 1.5, 2.5, -0.5, -1.5, 0.49, 0.51, -0.51, -0.49].map(bankersRound)).toEqual([0, 2, 2, 0, -2, 0, 1, -1, 0]);
  });
});

describe('word helpers', () => {
  it('packs MakeLong(lo, hi) as a signed 32-bit value', () => {
    expect(makeLong(289, 618)).toBe(618 * 65536 + 289);
    expect(makeLong(0xffff, 0xffff)).toBe(-1);
    expect(loWord(makeLong(289, 618))).toBe(289);
    expect(hiWord(makeLong(289, 618))).toBe(618);
    expect(hiWord(-1)).toBe(0xffff);
  });

  it('packs MakeWord(lo, hi)', () => {
    expect(makeWord(3, 2)).toBe(0x0203);
    expect(loByte(0x0203)).toBe(3);
    expect(hiByte(0x0203)).toBe(2);
  });
});

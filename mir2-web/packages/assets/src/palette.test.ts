import { describe, expect, it } from 'vitest';
import { PALETTE } from './palette';

describe('PALETTE', () => {
  it('has 256 opaque ARGB entries', () => {
    expect(PALETTE).toHaveLength(256);
    for (const c of PALETTE) expect(c >>> 24).toBe(0xff);
  });

  it('matches the known first and last entries of WeMadeLibrary.cs:77', () => {
    expect(PALETTE[0]).toBe(0xff000000);
    expect(PALETTE[1]).toBe(0xff800000);
    expect(PALETTE[255]).toBe(0xffffffff);
  });

  it('has pure black only at index 0 (colour key)', () => {
    const black = PALETTE.flatMap((c, i) => ((c & 0xffffff) === 0 ? [i] : []));
    expect(black).toEqual([0]);
  });
});

import { describe, expect, it } from 'vitest';
import {
  bodyOffset, CREATE_HAIR_STYLES, dressOf, hairOf, hairOffset, makeHumanFeature, nakedHumanFeature,
  raceOf, sexOfDress, weaponOf, weaponOffset,
} from './feature';

describe('feature packing (Grobal2.pas:2660-2706)', () => {
  it('packs race | weapon<<8 | hair<<16 | dress<<24 as an unsigned value', () => {
    const f = makeHumanFeature(0, 3, 4, 5);
    expect(f).toBe((3 << 24) + (5 << 16) + (4 << 8));
    expect([raceOf(f), dressOf(f), weaponOf(f), hairOf(f)]).toEqual([0, 3, 4, 5]);
    expect(makeHumanFeature(0, 255, 0, 0)).toBe(4278190080);
  });

  it('a naked human has dress = weapon = sex (ObjBase.pas:19992-20012)', () => {
    const f = nakedHumanFeature(1, 3);
    expect([dressOf(f), weaponOf(f), hairOf(f)]).toEqual([1, 1, 3]);
  });
});

describe('library offsets', () => {
  it('hair: 600 * (2h + sex) for h >= 1, none for h = 0, h clamped to 15', () => {
    expect(hairOffset(0, 1)).toBe(-1);
    expect(hairOffset(3, 0)).toBe(3600);
    expect(hairOffset(3, 1)).toBe(4200);
    expect(hairOffset(99, 0)).toBe(18000);
  });

  it('weapon only from 2 up; body = 600 * dress; sex = dress mod 2', () => {
    expect(weaponOffset(1)).toBe(-1);
    expect(weaponOffset(2)).toBe(1200);
    expect(bodyOffset(1)).toBe(600);
    expect(sexOfDress(3)).toBe(1);
  });

  it('offers hair styles 3..10 at creation', () => {
    expect(CREATE_HAIR_STYLES).toEqual([3, 4, 5, 6, 7, 8, 9, 10]);
  });
});

import { describe, expect, it } from 'vitest';
import { groundItemPlacement, itemZ } from './groundItems';
import { actorZ, objectZ } from './mapRenderer';

describe('ground items (PlayScn.pas:1268-1292)', () => {
  it('centres the DnItems frame in the cell', () => {
    expect(groundItemPlacement(10, 20, 30, 17)).toEqual({ x: 480 + 24 - 15, y: 640 + 16 - 8 });
  });

  it('draws after the front objects of the row and before its actors', () => {
    expect(itemZ(5)).toBeGreaterThan(objectZ(5, 699));
    expect(itemZ(5)).toBeLessThan(actorZ(5));
  });
});

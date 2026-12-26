import { describe, expect, it } from 'vitest';
import type { MapCell } from '@mir2/shared/map/mapFile';
import { backgroundRef, flatPlacement, frontRef, middlePlacement, middleRef, MIDDLE_Y_OFFSET, objectLibName, tallPlacement } from './cellLayers';

function cell(c: Partial<MapCell>): MapCell {
  return { bkImg: 0, midImg: 0, frImg: 0, doorIndex: 0, doorOffset: 0, aniFrame: 0, aniTick: 0, area: 0, light: 0, ...c };
}

describe('backgroundRef', () => {
  it('draws Tiles[bk-1] only at even x and even y, ignoring the block bit', () => {
    expect(backgroundRef(2, 4, cell({ bkImg: 0x8000 | 10 }))).toEqual({ lib: 'tiles', index: 9 });
    expect(backgroundRef(3, 4, cell({ bkImg: 10 }))).toBeNull();
    expect(backgroundRef(2, 5, cell({ bkImg: 10 }))).toBeNull();
    expect(backgroundRef(0, 0, cell({ bkImg: 0x8000 }))).toBeNull();
  });
});

describe('middleRef', () => {
  it('draws SmTiles[mid-1] and ignores 0xffff sentinels', () => {
    expect(middleRef(cell({ midImg: 7 }))).toEqual({ lib: 'smtiles', index: 6 });
    expect(middleRef(cell({ midImg: 0xffff }))).toBeNull();
    expect(middleRef(cell({}))).toBeNull();
  });
});

describe('objectLibName', () => {
  it('maps btArea 0 to objects and n to objects{n+1}', () => {
    expect(objectLibName(0)).toBe('objects');
    expect(objectLibName(1)).toBe('objects2');
    expect(objectLibName(3)).toBe('objects4');
    // MShare.pas:174, 789: g_WObjectArr is [0..14]; any other btArea (E702 and R001 have 255) uses Objects.
    expect(objectLibName(14)).toBe('objects15');
    expect(objectLibName(15)).toBe('objects');
    expect(objectLibName(255)).toBe('objects');
  });
});

describe('frontRef', () => {
  it('returns null without a front image', () => {
    expect(frontRef(cell({ frImg: 0x8000 }), 0)).toBeNull();
  });

  it('uses frImg-1 and the btArea library, ignoring the block bit', () => {
    expect(frontRef(cell({ frImg: 0x8000 | 100, area: 3 }), 0)).toEqual({ lib: 'objects4', index: 99, blend: false });
  });

  it('animates: fr += (aniCount mod (ani + ani*tick)) div (1 + tick)', () => {
    const c = cell({ frImg: 100, aniFrame: 4, aniTick: 1 });
    expect([0, 1, 2, 3, 7, 8].map((n) => frontRef(c, n)!.index)).toEqual([99, 99, 100, 100, 102, 99]);
  });

  it('reads the blend bit 0x80 from btAniFrame', () => {
    expect(frontRef(cell({ frImg: 5, aniFrame: 0x80 | 2, aniTick: 0 }), 1)).toEqual({ lib: 'objects', index: 5, blend: true });
  });

  it('adds the door offset only for an open door', () => {
    expect(frontRef(cell({ frImg: 50, doorIndex: 0x81, doorOffset: 0x80 | 3 }), 0)!.index).toBe(52);
    expect(frontRef(cell({ frImg: 50, doorIndex: 0x81, doorOffset: 3 }), 0)!.index).toBe(49);
    expect(frontRef(cell({ frImg: 50, doorIndex: 0x80, doorOffset: 0x80 | 3 }), 0)!.index).toBe(49);
  });
});

describe('placements', () => {
  const flat = { width: 48, height: 32, offX: 5, offY: 6 };
  const tall = { width: 96, height: 200, offX: 10, offY: 20 };

  it('pass 1 draws only 48x32 frames, at the cell', () => {
    expect(flatPlacement(3, 4, flat)).toEqual({ x: 144, y: 128, additive: false });
    expect(flatPlacement(3, 4, tall)).toBeNull();
  });

  it('pass 2 draws other frames bottom-aligned', () => {
    expect(tallPlacement(3, 4, tall, false)).toEqual({ x: 144, y: 160 - 200, additive: false });
    expect(tallPlacement(3, 4, flat, false)).toBeNull();
  });

  it('pass 2 draws blended frames additive at (n + offX - 2, m + offY - 68)', () => {
    expect(tallPlacement(3, 4, tall, true)).toEqual({ x: 144 + 10 - 2, y: 128 + 20 - 68, additive: true });
    expect(tallPlacement(3, 4, flat, true)).toEqual({ x: 144 + 5 - 2, y: 128 + 6 - 68, additive: true });
  });
});

describe('middlePlacement', () => {
  it('draws SmTiles one cell lower than the background (PlayScn.pas:555 vs 581)', () => {
    expect(MIDDLE_Y_OFFSET).toBe(32);
    expect(middlePlacement(3, 4)).toEqual({ x: 144, y: 160 });
  });
});

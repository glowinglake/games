import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { scanMapLibraries } from './mapLibraries';

describe('scanMapLibraries', () => {
  it('finds the highest frame index per library, with animation and door offsets', () => {
    const map = parseMap(buildMapBytes(8, 4, {
      '0,0': { bkImg: 5 },
      '1,0': { bkImg: 9 }, // odd x: no background tile is drawn here
      '2,2': { bkImg: 0x8000 | 7 },
      '1,1': { midImg: 3 },
      '0,1': { midImg: 0xffff }, // border sentinel ignored on map 3
      '3,1': { frImg: 10 },
      '4,1': { frImg: 0x8000 | 20, area: 5, aniFrame: 0x80 | 4 },
      '5,1': { frImg: 30, area: 3, doorIndex: 0x81, doorOffset: 2 },
    }));
    expect(scanMapLibraries(map)).toEqual({
      maxTile: 6,
      maxSmTile: 2,
      maxObject: { objects: 9, objects6: 22, objects4: 31 },
    });
  });

  it('reports -1 for unused tile libraries', () => {
    expect(scanMapLibraries(parseMap(buildMapBytes(2, 2)))).toEqual({ maxTile: -1, maxSmTile: -1, maxObject: {} });
  });
});

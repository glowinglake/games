// Which libraries (and up to which frame) a map needs.
// Tiles: PlayScn.pas:541-594 (background only at even x and y). Front objects: PlayScn.pas:1140-1160
// (frame = fr - 1 + animation step up to ani - 1 + open-door offset).
import type { MirMap } from '@mir2/shared/map/mapFile';
import { objectLibName } from '@mir2/shared/map/objectLib';

export interface MapLibraryUse {
  /** Highest Tiles index, -1 if none. */
  maxTile: number;
  /** Highest SmTiles index, -1 if none. */
  maxSmTile: number;
  /** Highest index per objects library. */
  maxObject: Record<string, number>;
}

export function scanMapLibraries(map: MirMap): MapLibraryUse {
  let maxTile = -1;
  let maxSmTile = -1;
  const maxObject: Record<string, number> = {};
  for (let x = 0; x < map.width; x++) {
    for (let y = 0; y < map.height; y++) {
      const c = map.cell(x, y);
      const bk = c.bkImg & 0x7fff;
      if (x % 2 === 0 && y % 2 === 0 && bk > 0) maxTile = Math.max(maxTile, bk - 1);
      if (c.midImg > 0 && c.midImg !== 0xffff) maxSmTile = Math.max(maxSmTile, c.midImg - 1);
      const fr = c.frImg & 0x7fff;
      if (fr === 0) continue;
      const ani = c.aniFrame & 0x7f;
      const door = (c.doorIndex & 0x7f) > 0 ? c.doorOffset & 0x7f : 0;
      const index = fr - 1 + (ani > 0 ? ani - 1 : 0) + door;
      const lib = objectLibName(c.area);
      maxObject[lib] = Math.max(maxObject[lib] ?? -1, index);
    }
  }
  return { maxTile, maxSmTile, maxObject };
}

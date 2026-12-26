// Test helper: builds the bytes of a .map file (layout in mapFile.ts). Cells not listed stay zero.
// Key format of `cells`: "x,y".
import { MAP_CELL_SIZE, MAP_HEADER_SIZE, type MapCell } from './mapFile';

export function buildMapBytes(width: number, height: number, cells: Record<string, Partial<MapCell>> = {}): Uint8Array {
  const bytes = new Uint8Array(MAP_HEADER_SIZE + width * height * MAP_CELL_SIZE);
  const v = new DataView(bytes.buffer);
  v.setUint16(0, width, true);
  v.setUint16(2, height, true);
  for (const [key, c] of Object.entries(cells)) {
    const [x, y] = key.split(',').map(Number);
    const o = MAP_HEADER_SIZE + (x * height + y) * MAP_CELL_SIZE;
    v.setUint16(o, c.bkImg ?? 0, true);
    v.setUint16(o + 2, c.midImg ?? 0, true);
    v.setUint16(o + 4, c.frImg ?? 0, true);
    bytes[o + 6] = c.doorIndex ?? 0;
    bytes[o + 7] = c.doorOffset ?? 0;
    bytes[o + 8] = c.aniFrame ?? 0;
    bytes[o + 9] = c.aniTick ?? 0;
    bytes[o + 10] = c.area ?? 0;
    bytes[o + 11] = c.light ?? 0;
  }
  return bytes;
}

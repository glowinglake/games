import { describe, expect, it } from 'vitest';
import { MAP_CELL_SIZE, MAP_HEADER_SIZE, parseMap, type MapCell } from './mapFile';

/** Builds a map file. Cells not listed stay zero. Key format: "x,y". */
function buildMap(width: number, height: number, cells: Record<string, Partial<MapCell>> = {}): Uint8Array {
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

describe('parseMap', () => {
  it('reads width and height from the header', () => {
    const map = parseMap(buildMap(3, 2));
    expect(map.width).toBe(3);
    expect(map.height).toBe(2);
  });

  it('stores cells column-major: offset = 52 + (x * height + y) * 12', () => {
    const bytes = buildMap(3, 2);
    new DataView(bytes.buffer).setUint16(52 + (1 * 2 + 0) * 12, 777, true);
    const map = parseMap(bytes);
    expect(map.cell(1, 0).bkImg).toBe(777);
    expect(map.cell(0, 1).bkImg).toBe(0);
  });

  it('decodes every field of the 12-byte cell record', () => {
    const cell: MapCell = {
      bkImg: 0x8005, midImg: 12, frImg: 0x8123, doorIndex: 0x83, doorOffset: 0x82,
      aniFrame: 0x84, aniTick: 2, area: 3, light: 9,
    };
    const map = parseMap(buildMap(4, 5, { '2,3': cell }));
    expect(map.cell(2, 3)).toEqual(cell);
  });

  it('accepts a DataView over a sub-array (non-zero byteOffset)', () => {
    const inner = buildMap(2, 2, { '1,1': { midImg: 5 } });
    const outer = new Uint8Array(inner.length + 7);
    outer.set(inner, 7);
    expect(parseMap(outer.subarray(7)).cell(1, 1).midImg).toBe(5);
  });

  it('throws when the file is shorter than the header says', () => {
    const bytes = buildMap(3, 3).subarray(0, 52 + 8 * 12);
    expect(() => parseMap(bytes)).toThrow(/map size/);
  });

  it('throws for a cell outside the map', () => {
    const map = parseMap(buildMap(2, 2));
    expect(() => map.cell(2, 0)).toThrow(RangeError);
    expect(() => map.cell(0, -1)).toThrow(RangeError);
  });
});

// Mir 2 .map file reader.
// Layout: MirClient/MapUnit.pas:25-48, M2Server/Envir.pas:17-35 and 936-975.
// Header 52 bytes: u16 width, u16 height, then title/date/reserved (not used).
// Cells: 12 bytes each, column-major.

export const MAP_HEADER_SIZE = 52;
export const MAP_CELL_SIZE = 12;

export interface MapCell {
  bkImg: number;      // wBkImg; bit 0x8000 = blocked (Envir.pas)
  midImg: number;     // wMidImg
  frImg: number;      // wFrImg; bit 0x8000 = blocked
  doorIndex: number;  // btDoorIndex; bit 0x80 = door, id = & 0x7F
  doorOffset: number; // btDoorOffset; bit 0x80 = open
  aniFrame: number;   // btAniFrame; bit 0x80 = blend
  aniTick: number;    // btAniTick
  area: number;       // btArea: objects library number
  light: number;      // btLight
}

export interface MirMap {
  readonly width: number;
  readonly height: number;
  cell(x: number, y: number): MapCell;
}

export function parseMap(bytes: Uint8Array): MirMap {
  if (bytes.length < MAP_HEADER_SIZE) {
    throw new Error(`map size ${bytes.length} is smaller than the ${MAP_HEADER_SIZE}-byte header`);
  }
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const width = view.getUint16(0, true);
  const height = view.getUint16(2, true);
  const expected = MAP_HEADER_SIZE + width * height * MAP_CELL_SIZE;
  if (bytes.length < expected) {
    throw new Error(`map size ${bytes.length} < ${expected} expected for ${width}x${height}`);
  }
  return {
    width,
    height,
    cell(x: number, y: number): MapCell {
      if (x < 0 || y < 0 || x >= width || y >= height) {
        throw new RangeError(`cell (${x},${y}) is outside ${width}x${height}`);
      }
      const o = MAP_HEADER_SIZE + (x * height + y) * MAP_CELL_SIZE;
      return {
        bkImg: view.getUint16(o, true),
        midImg: view.getUint16(o + 2, true),
        frImg: view.getUint16(o + 4, true),
        doorIndex: view.getUint8(o + 6),
        doorOffset: view.getUint8(o + 7),
        aniFrame: view.getUint8(o + 8),
        aniTick: view.getUint8(o + 9),
        area: view.getUint8(o + 10),
        light: view.getUint8(o + 11),
      };
    },
  };
}

// Atlas output format. Written by packages/assets, read by packages/client.
// Per library directory: manifest.json, and per chunk of `chunkSize` frames:
// c<k>.idx + c<k>_p<n>.png. Chunk k holds frames [k*chunkSize, (k+1)*chunkSize).
//
// .idx (little-endian): "MIDX", u32 version = 1, u32 frameCount, u16 pageCount,
// then per frame 14 bytes: u16 page (0xFFFF = empty), u16 x, u16 y, u16 w, u16 h,
// i16 offX, i16 offY.

export type BlendMode = 'normal' | 'add';

export interface LibraryManifest {
  name: string;
  frameCount: number;
  chunkSize: number;
  blend: BlendMode;
  chunks: { idx: string; pages: string[] }[];
}

export interface AtlasEntry {
  page: number;
  x: number;
  y: number;
  w: number;
  h: number;
  offX: number;
  offY: number;
}

export interface AtlasIndex {
  pageCount: number;
  entries: AtlasEntry[];
}

export const ATLAS_INDEX_VERSION = 1;
export const EMPTY_PAGE = 0xffff;
export const EMPTY_ENTRY: Readonly<AtlasEntry> = Object.freeze({
  page: EMPTY_PAGE, x: 0, y: 0, w: 0, h: 0, offX: 0, offY: 0,
});

const MAGIC = [0x4d, 0x49, 0x44, 0x58]; // "MIDX"
const HEADER_SIZE = 14;
const ENTRY_SIZE = 14;

export function encodeAtlasIndex(index: AtlasIndex): Uint8Array {
  const bytes = new Uint8Array(HEADER_SIZE + index.entries.length * ENTRY_SIZE);
  const v = new DataView(bytes.buffer);
  bytes.set(MAGIC, 0);
  v.setUint32(4, ATLAS_INDEX_VERSION, true);
  v.setUint32(8, index.entries.length, true);
  v.setUint16(12, index.pageCount, true);
  index.entries.forEach((e, i) => {
    const o = HEADER_SIZE + i * ENTRY_SIZE;
    v.setUint16(o, e.page, true);
    v.setUint16(o + 2, e.x, true);
    v.setUint16(o + 4, e.y, true);
    v.setUint16(o + 6, e.w, true);
    v.setUint16(o + 8, e.h, true);
    v.setInt16(o + 10, e.offX, true);
    v.setInt16(o + 12, e.offY, true);
  });
  return bytes;
}

export function decodeAtlasIndex(bytes: Uint8Array): AtlasIndex {
  if (bytes.length < HEADER_SIZE) throw new Error(`atlas index length ${bytes.length} is too short`);
  if (!MAGIC.every((b, i) => bytes[i] === b)) throw new Error('atlas index has bad magic');
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const version = v.getUint32(4, true);
  if (version !== ATLAS_INDEX_VERSION) throw new Error(`atlas index version ${version} is not supported`);
  const count = v.getUint32(8, true);
  const pageCount = v.getUint16(12, true);
  if (bytes.length !== HEADER_SIZE + count * ENTRY_SIZE) {
    throw new Error(`atlas index length ${bytes.length} does not match ${count} entries`);
  }
  const entries: AtlasEntry[] = [];
  for (let i = 0; i < count; i++) {
    const o = HEADER_SIZE + i * ENTRY_SIZE;
    entries.push({
      page: v.getUint16(o, true),
      x: v.getUint16(o + 2, true),
      y: v.getUint16(o + 4, true),
      w: v.getUint16(o + 6, true),
      h: v.getUint16(o + 8, true),
      offX: v.getInt16(o + 10, true),
      offY: v.getInt16(o + 12, true),
    });
  }
  return { pageCount, entries };
}

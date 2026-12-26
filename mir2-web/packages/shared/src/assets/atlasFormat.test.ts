import { describe, expect, it } from 'vitest';
import { decodeAtlasIndex, EMPTY_ENTRY, EMPTY_PAGE, encodeAtlasIndex, type AtlasIndex } from './atlasFormat';

const sample: AtlasIndex = {
  pageCount: 2,
  entries: [
    { page: 0, x: 0, y: 0, w: 96, h: 64, offX: 0, offY: 0 },
    { ...EMPTY_ENTRY },
    { page: 1, x: 2047, y: 1, w: 3000, h: 5, offX: -32768, offY: 32767 },
  ],
};

describe('atlas index', () => {
  it('round-trips entries, including empty entries and signed offsets', () => {
    expect(decodeAtlasIndex(encodeAtlasIndex(sample))).toEqual(sample);
  });

  it('writes header "MIDX", version 1, frame count, page count; 14 bytes per entry', () => {
    const bytes = encodeAtlasIndex(sample);
    expect(String.fromCharCode(...bytes.subarray(0, 4))).toBe('MIDX');
    const v = new DataView(bytes.buffer);
    expect(v.getUint32(4, true)).toBe(1);
    expect(v.getUint32(8, true)).toBe(3);
    expect(v.getUint16(12, true)).toBe(2);
    expect(bytes.length).toBe(14 + 3 * 14);
    expect(v.getUint16(14 + 14, true)).toBe(EMPTY_PAGE);
  });

  it('decodes from a sub-array with a non-zero byteOffset', () => {
    const inner = encodeAtlasIndex(sample);
    const outer = new Uint8Array(inner.length + 3);
    outer.set(inner, 3);
    expect(decodeAtlasIndex(outer.subarray(3))).toEqual(sample);
  });

  it('rejects bad magic and wrong length', () => {
    const bytes = encodeAtlasIndex(sample);
    const badMagic = bytes.slice();
    badMagic[0] = 0;
    expect(() => decodeAtlasIndex(badMagic)).toThrow(/magic/);
    expect(() => decodeAtlasIndex(bytes.subarray(0, bytes.length - 1))).toThrow(/length/);
  });
});

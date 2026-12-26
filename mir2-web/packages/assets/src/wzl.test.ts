import { deflateSync } from 'node:zlib';
import { describe, expect, it } from 'vitest';
import { PALETTE } from './palette';
import { encodeWzl, TEST_WZL_HEADER_SIZE } from './testing/encodeWzl';
import { decodeWzlFrame } from './wzl';

function rgbaOf(argb: number): number[] {
  return [(argb >>> 16) & 0xff, (argb >>> 8) & 0xff, argb & 0xff, 255];
}
const CLEAR = [0, 0, 0, 0];

describe('decodeWzlFrame', () => {
  it('decodes a hand-built 8-bit frame: bottom-up rows, 4-byte stride, signed offsets', () => {
    // 1x2 image: top pixel = index 1, bottom pixel = index 255. Stride = 4 bytes.
    const raw = Uint8Array.from([255, 0, 0, 0, 1, 0, 0, 0]); // first stored row = bottom row
    const z = deflateSync(raw);
    const file = new Uint8Array(64 + 16 + z.length);
    const v = new DataView(file.buffer);
    file[64] = 3;
    v.setInt16(68, 1, true);
    v.setInt16(70, 2, true);
    v.setInt16(72, -5, true);
    v.setInt16(74, 7, true);
    v.setInt32(76, z.length, true);
    file.set(z, 80);
    const f = decodeWzlFrame(file, 64);
    expect(f).toMatchObject({ width: 1, height: 2, offX: -5, offY: 7 });
    expect(Array.from(f!.rgba)).toEqual([128, 0, 0, 255, 255, 255, 255, 255]);
  });

  it('decodes an 8-bit frame with odd width (row padding) and index 0 as transparent', () => {
    const pixels = [1, 2, 3, 0, 4, 255];
    const { wzl } = encodeWzl([{ width: 3, height: 2, offX: 0, offY: 0, bpp: 8, pixels }]);
    const f = decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)!;
    const expected = pixels.flatMap((p) => (p === 0 ? CLEAR : rgbaOf(PALETTE[p])));
    expect(Array.from(f.rgba)).toEqual(expected);
  });

  it('decodes 16-bit RGB565 like Crystal convert16bitTo32bit', () => {
    const { wzl } = encodeWzl([{ width: 3, height: 1, offX: 0, offY: 0, bpp: 16, pixels: [0xf800, 0x07e0, 0x001f] }]);
    const f = decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)!;
    expect(Array.from(f.rgba)).toEqual([248, 0, 0, 255, 0, 252, 0, 255, 0, 0, 248, 255]);
  });

  it('decodes a hand-built 16-bit frame with odd width and two rows (ignores row padding)', () => {
    // 3x2, stride = 8 bytes (6 pixel bytes + 2 padding). Rows are stored bottom-up.
    const raw = Uint8Array.from([
      0xff, 0xff, 0x00, 0x00, 0x01, 0x00, 0xaa, 0xaa, // bottom row + padding
      0x00, 0xf8, 0xe0, 0x07, 0x1f, 0x00, 0xbb, 0xbb, // top row + padding
    ]);
    const z = deflateSync(raw);
    const file = new Uint8Array(64 + 16 + z.length);
    const v = new DataView(file.buffer);
    file[64] = 5;
    v.setInt16(68, 3, true);
    v.setInt16(70, 2, true);
    v.setInt16(72, 0, true);
    v.setInt16(74, 0, true);
    v.setInt32(76, z.length, true);
    file.set(z, 80);
    const f = decodeWzlFrame(file, 64);
    expect(f).toMatchObject({ width: 3, height: 2, offX: 0, offY: 0 });
    expect(Array.from(f!.rgba)).toEqual([
      248, 0, 0, 255, 0, 252, 0, 255, 0, 0, 248, 255,
      248, 252, 248, 255, 0, 0, 0, 0, 0, 0, 8, 255,
    ]);
  });

  it('makes 16-bit 0x0000 transparent and keeps near-black opaque', () => {
    const { wzl } = encodeWzl([{ width: 3, height: 1, offX: 0, offY: 0, bpp: 16, pixels: [0x0000, 0x0001, 0xffff] }]);
    const f = decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)!;
    expect(Array.from(f.rgba)).toEqual([...CLEAR, 0, 0, 8, 255, 248, 252, 248, 255]);
  });

  it('decodes a width that is a multiple of 4 (no padding) in 8-bit and 16-bit', () => {
    const pixels = [1, 2, 3, 4, 5, 6, 7, 8];
    const { wzl, wzx } = encodeWzl([
      { width: 4, height: 2, offX: 0, offY: 0, bpp: 8, pixels },
      { width: 4, height: 2, offX: 0, offY: 0, bpp: 16, pixels: pixels.map((p) => p << 11) },
    ]);
    const second = new DataView(wzx.buffer).getInt32(52, true);
    expect(Array.from(decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)!.rgba)).toEqual(pixels.flatMap((p) => rgbaOf(PALETTE[p])));
    expect(Array.from(decodeWzlFrame(wzl, second)!.rgba)).toEqual(pixels.flatMap((p) => [p << 3, 0, 0, 255]));
  });

  it('returns null for offset 0 and for a blank frame (compressedSize 0)', () => {
    const { wzl } = encodeWzl([{ width: 5, height: 5, offX: 0, offY: 0, bpp: 8, pixels: [], blank: true }]);
    expect(decodeWzlFrame(wzl, 0)).toBeNull();
    expect(decodeWzlFrame(wzl, TEST_WZL_HEADER_SIZE)).toBeNull();
  });

  it('throws when the offset or the data is outside the file', () => {
    const { wzl } = encodeWzl([{ width: 2, height: 2, offX: 0, offY: 0, bpp: 8, pixels: [1, 1, 1, 1] }]);
    expect(() => decodeWzlFrame(wzl, wzl.length - 4)).toThrow(/outside/);
    expect(() => decodeWzlFrame(wzl.subarray(0, wzl.length - 2), TEST_WZL_HEADER_SIZE)).toThrow(/outside/);
  });
});

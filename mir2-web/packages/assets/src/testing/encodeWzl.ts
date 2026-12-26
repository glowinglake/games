// Test helper: builds synthetic Shanda .wzl/.wzx files.
// Mirrors the layout read by ../wzl.ts and ../wzx.ts. Only for tests.
import { deflateSync } from 'node:zlib';

export interface TestFrame {
  width: number;
  height: number;
  offX: number;
  offY: number;
  bpp: 8 | 16;
  /** Top-down pixel values, length width*height: palette index (8-bit) or RGB565 (16-bit). */
  pixels: number[];
  /** Write a header with compressedSize 0 and no pixel data. */
  blank?: boolean;
}

export const TEST_WZL_HEADER_SIZE = 64;

/** Rows bottom-up, each row padded to a 4-byte stride. */
export function encodeFramePixels(f: TestFrame): Uint8Array {
  const stride = (((f.width * f.bpp) + 31) >> 5) * 4;
  const raw = new Uint8Array(stride * f.height);
  for (let row = 0; row < f.height; row++) {
    const y = f.height - 1 - row;
    for (let x = 0; x < f.width; x++) {
      const value = f.pixels[y * f.width + x];
      if (f.bpp === 8) {
        raw[row * stride + x] = value;
      } else {
        raw[row * stride + x * 2] = value & 0xff;
        raw[row * stride + x * 2 + 1] = value >> 8;
      }
    }
  }
  return raw;
}

/** `null` frames get offset 0 in the index. */
export function encodeWzl(frames: (TestFrame | null)[]): { wzl: Uint8Array; wzx: Uint8Array } {
  const parts: Uint8Array[] = [new Uint8Array(TEST_WZL_HEADER_SIZE)];
  const offsets: number[] = [];
  let pos = TEST_WZL_HEADER_SIZE;
  for (const f of frames) {
    if (!f) {
      offsets.push(0);
      continue;
    }
    const data = f.blank ? new Uint8Array(0) : deflateSync(encodeFramePixels(f));
    const header = new Uint8Array(16);
    const v = new DataView(header.buffer);
    header[0] = f.bpp === 16 ? 5 : 3;
    v.setInt16(4, f.width, true);
    v.setInt16(6, f.height, true);
    v.setInt16(8, f.offX, true);
    v.setInt16(10, f.offY, true);
    v.setInt32(12, data.length, true);
    offsets.push(pos);
    parts.push(header, data);
    pos += header.length + data.length;
  }
  const wzx = new Uint8Array(48 + offsets.length * 4);
  const xv = new DataView(wzx.buffer);
  xv.setInt32(44, offsets.length, true);
  offsets.forEach((o, i) => xv.setInt32(48 + i * 4, o, true));
  return { wzl: new Uint8Array(Buffer.concat(parts)), wzx };
}

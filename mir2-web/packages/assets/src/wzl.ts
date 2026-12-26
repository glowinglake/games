// Shanda .wzl frame decoder.
// Reference: Crystal LibraryEditor/Graphics/WeMadeLibrary.cs (MIT):
//   header 313-363 (type 1), zlib 386-394, pixels 437-471, convert16bitTo32bit 223-229.
// Frame at `offset`: u8 format (5 = 16-bit RGB565, else 8-bit palette), 3 pad bytes,
// i16 width, i16 height, i16 offX, i16 offY, i32 compressedSize; zlib data at offset + 16.
// Rows are bottom-up; each row is padded to a 4-byte stride.
// Mir uses colour-key black: an output pixel with RGB 0,0,0 is transparent.
import { inflateSync } from 'node:zlib';
import { PALETTE } from './palette';

export const WZL_FRAME_HEADER_SIZE = 16;

export interface DecodedFrame {
  width: number;
  height: number;
  offX: number;
  offY: number;
  /** Top-down RGBA, length width*height*4. */
  rgba: Uint8Array;
}

/** Returns null for an empty frame. Throws on data that cannot be decoded. */
export function decodeWzlFrame(wzl: Uint8Array, offset: number): DecodedFrame | null {
  if (offset === 0) return null;
  if (offset < 0 || offset + WZL_FRAME_HEADER_SIZE > wzl.length) {
    throw new Error(`frame header at ${offset} is outside the file (${wzl.length} bytes)`);
  }
  const view = new DataView(wzl.buffer, wzl.byteOffset, wzl.byteLength);
  const is16 = view.getUint8(offset) === 5;
  const width = view.getInt16(offset + 4, true);
  const height = view.getInt16(offset + 6, true);
  const offX = view.getInt16(offset + 8, true);
  const offY = view.getInt16(offset + 10, true);
  const size = view.getInt32(offset + 12, true);
  if (size === 0 || width <= 0 || height <= 0) return null;

  const start = offset + WZL_FRAME_HEADER_SIZE;
  if (size < 0 || start + size > wzl.length) {
    throw new Error(`frame data ${start}+${size} is outside the file (${wzl.length} bytes)`);
  }
  const raw = inflateSync(wzl.subarray(start, start + size));
  const stride = (((width * (is16 ? 16 : 8)) + 31) >> 5) * 4;
  if (raw.length < stride * height) {
    throw new Error(`pixel data ${raw.length} bytes < ${stride * height} for ${width}x${height}`);
  }

  const rgba = new Uint8Array(width * height * 4);
  for (let row = 0; row < height; row++) {
    const y = height - 1 - row;
    const src = row * stride;
    for (let x = 0; x < width; x++) {
      let r: number;
      let g: number;
      let b: number;
      if (is16) {
        const c = raw[src + x * 2] | (raw[src + x * 2 + 1] << 8);
        r = (c & 0xf800) >> 8;
        g = (c & 0x07e0) >> 3;
        b = (c & 0x001f) << 3;
      } else {
        const argb = PALETTE[raw[src + x]];
        r = (argb >>> 16) & 0xff;
        g = (argb >>> 8) & 0xff;
        b = argb & 0xff;
      }
      const d = (y * width + x) * 4;
      rgba[d] = r;
      rgba[d + 1] = g;
      rgba[d + 2] = b;
      rgba[d + 3] = (r | g | b) === 0 ? 0 : 255;
    }
  }
  return { width, height, offX, offY, rgba };
}

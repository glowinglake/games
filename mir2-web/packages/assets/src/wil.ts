// Korean (Wemade) .wil + .wix reader, the "new WeMade" format (Crystal LibraryEditor/Graphics/WeMadeLibrary.cs, MIT:
// type 2, picked when .wil byte 40 is 1 or 6).
// .wix: 52-byte header (title, frame count at 44), then int32 LE offsets into the .wil while 4 bytes remain.
// .wil frame at `offset`: i16 width, i16 height, i16 offX, i16 offY, 2 x i16 unused, i32 size; then `size` bytes:
// u8 flag (8 = raw deflate follows), 5 unused bytes, then the pixel data (deflated when the flag is 8).
// Pixels: RGB565, 2 bytes each, no row padding, rows bottom-up. Colour-key black is transparent, as in .wzl.
// Checked 2026-11-19 against Shanda frames (mon3, objects, tiles): same transparency mask, colours within ~2/255.
import { inflateRawSync } from 'node:zlib';
import type { DecodedFrame } from './wzl';

export const WIX_HEADER_SIZE = 52;
export const WIL_FRAME_HEADER_SIZE = 16;
const WIL_DATA_HEADER_SIZE = 6;
const FLAG_DEFLATE = 8;

export interface WixIndex {
  offsets: number[];
  headerCount: number;
}

export function readWix(bytes: Uint8Array): WixIndex {
  if (bytes.length < WIX_HEADER_SIZE) throw new Error(`wix file is too short: ${bytes.length} bytes`);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const count = Math.floor((bytes.length - WIX_HEADER_SIZE) / 4);
  const offsets = new Array<number>(count);
  for (let i = 0; i < count; i++) offsets[i] = view.getInt32(WIX_HEADER_SIZE + i * 4, true);
  return { offsets, headerCount: view.getInt32(44, true) };
}

/** Returns null for an empty frame. Throws on data that cannot be decoded. */
export function decodeWilFrame(wil: Uint8Array, offset: number): DecodedFrame | null {
  if (offset <= 0) return null;
  if (offset + WIL_FRAME_HEADER_SIZE > wil.length) {
    throw new Error(`frame header at ${offset} is outside the file (${wil.length} bytes)`);
  }
  const view = new DataView(wil.buffer, wil.byteOffset, wil.byteLength);
  const width = view.getInt16(offset, true);
  const height = view.getInt16(offset + 2, true);
  const offX = view.getInt16(offset + 4, true);
  const offY = view.getInt16(offset + 6, true);
  const size = view.getInt32(offset + 12, true);
  if (width <= 0 || height <= 0 || size < WIL_DATA_HEADER_SIZE) return null;
  const start = offset + WIL_FRAME_HEADER_SIZE;
  if (start + size > wil.length) throw new Error(`frame data ${start}+${size} is outside the file (${wil.length} bytes)`);
  const body = wil.subarray(start + WIL_DATA_HEADER_SIZE, start + size);
  const raw = wil[start] === FLAG_DEFLATE ? inflateRawSync(body) : body;
  if (raw.length < width * height * 2) {
    throw new Error(`pixel data ${raw.length} bytes < ${width * height * 2} for ${width}x${height} (16-bit)`);
  }

  const rgba = new Uint8Array(width * height * 4);
  for (let row = 0; row < height; row++) {
    const y = height - 1 - row;
    for (let x = 0; x < width; x++) {
      const k = (row * width + x) * 2;
      const c = raw[k] | (raw[k + 1] << 8);
      const r = (c & 0xf800) >> 8;
      const g = (c & 0x07e0) >> 3;
      const b = (c & 0x001f) << 3;
      const d = (y * width + x) * 4;
      rgba[d] = r;
      rgba[d + 1] = g;
      rgba[d + 2] = b;
      rgba[d + 3] = (r | g | b) === 0 ? 0 : 255;
    }
  }
  return { width, height, offX, offY, rgba };
}

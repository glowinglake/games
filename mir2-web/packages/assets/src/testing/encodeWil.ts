// Test helper: builds synthetic Korean (Wemade, "new WeMade" type 2) .wil/.wix files, the layout ../wil.ts reads.
import { deflateRawSync } from 'node:zlib';

export interface TestWilFrame {
  width: number;
  height: number;
  offX: number;
  offY: number;
  /** Top-down RGB565 values, length width*height. */
  pixels: number[];
  /** Store the pixels without deflate (flag 0). */
  stored?: boolean;
}

const WIL_HEADER_SIZE = 56;

export function encodeWil(frames: (TestWilFrame | null)[]): { wil: Uint8Array; wix: Uint8Array } {
  const parts: Uint8Array[] = [new Uint8Array(WIL_HEADER_SIZE)];
  let pos = WIL_HEADER_SIZE;
  const offsets: number[] = [];
  for (const f of frames) {
    if (!f) {
      offsets.push(0);
      continue;
    }
    const px = new Uint8Array(f.width * f.height * 2);
    for (let row = 0; row < f.height; row++) {
      const y = f.height - 1 - row;
      for (let x = 0; x < f.width; x++) {
        const v = f.pixels[y * f.width + x];
        px[(row * f.width + x) * 2] = v & 0xff;
        px[(row * f.width + x) * 2 + 1] = v >> 8;
      }
    }
    const body = f.stored ? px : deflateRawSync(px);
    const head = new Uint8Array(16 + 6);
    const v = new DataView(head.buffer);
    v.setInt16(0, f.width, true);
    v.setInt16(2, f.height, true);
    v.setInt16(4, f.offX, true);
    v.setInt16(6, f.offY, true);
    v.setInt32(12, 6 + body.length, true);
    head[16] = f.stored ? 0 : 8;
    offsets.push(pos);
    parts.push(head, body);
    pos += head.length + body.length;
  }
  const wil = new Uint8Array(pos);
  let at = 0;
  for (const p of parts) {
    wil.set(p, at);
    at += p.length;
  }
  const wix = new Uint8Array(52 + offsets.length * 4);
  const wv = new DataView(wix.buffer);
  wv.setInt32(44, offsets.length, true);
  offsets.forEach((o, i) => wv.setInt32(52 + i * 4, o, true));
  return { wil, wix };
}

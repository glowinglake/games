import { Texture } from 'pixi.js';
import { afterEach, describe, expect, it } from 'vitest';
import { checkSelect, frameMask, maskAt, setPixelReader } from './frameMask';
import type { FrameTexture } from './libLoader';

const frame = (w: number, h: number): FrameTexture => ({ texture: Texture.EMPTY, width: w, height: h, offX: 0, offY: 0 });

/** RGBA pixels with alpha 255 where `opaque` says so. */
function pixels(w: number, h: number, opaque: (x: number, y: number) => boolean): Uint8ClampedArray {
  const px = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (opaque(x, y)) px[(y * w + x) * 4 + 3] = 255;
  return px;
}

afterEach(() => setPixelReader(null));

describe('frameMask / checkSelect (Actor.pas:1947-1960)', () => {
  it('needs the pixel and its 4 neighbours opaque; outside the frame is transparent', () => {
    setPixelReader((f) => pixels(f.width, f.height, (x, y) => x >= 1 && x <= 3 && y >= 1 && y <= 3));
    const m = frameMask(frame(6, 6))!;
    expect([maskAt(m, 1, 1), maskAt(m, 0, 0), maskAt(m, -1, 2), maskAt(m, 9, 2)]).toEqual([true, false, false, false]);
    expect(checkSelect(m, 2, 2)).toBe(true); // the centre of the 3 x 3 block
    expect(checkSelect(m, 1, 2)).toBe(false); // its left neighbour is transparent
  });

  it('reads each frame once and gives null when the pixels cannot be read', () => {
    let reads = 0;
    setPixelReader((f) => {
      reads++;
      return pixels(f.width, f.height, () => true);
    });
    const f = frame(4, 4);
    frameMask(f);
    frameMask(f);
    expect(reads).toBe(1);
    setPixelReader(() => null);
    expect(frameMask(frame(4, 4))).toBeNull();
  });
});

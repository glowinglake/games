// Pixel hit test for an image: Delphi lets a click through where the image has no pixel (DBottomInRealArea,
// FState.pas:3895-3910: `d.Pixels[X, Y] > 0`). Our converted frames are PNG, where such a pixel has alpha 0.
import type { FrameTexture } from '../assets/libLoader';

export class AlphaMask {
  constructor(readonly width: number, readonly height: number, private readonly alpha: Uint8Array) {}

  /** True on a visible pixel; false outside the image. */
  opaque(x: number, y: number): boolean {
    const px = Math.floor(x);
    const py = Math.floor(y);
    if (px < 0 || py < 0 || px >= this.width || py >= this.height) return false;
    return this.alpha[py * this.width + px] > 0;
  }
}

/** Reads the alpha of a loaded frame (browser only; null when there is no canvas). */
export function alphaMaskOf(frame: FrameTexture): AlphaMask | null {
  if (typeof document === 'undefined') return null;
  const src = frame.texture.source.resource as CanvasImageSource | undefined;
  if (!src) return null;
  const canvas = document.createElement('canvas');
  canvas.width = frame.width;
  canvas.height = frame.height;
  const g = canvas.getContext('2d', { willReadFrequently: true });
  if (!g) return null;
  const f = frame.texture.frame;
  g.drawImage(src, f.x, f.y, f.width, f.height, 0, 0, frame.width, frame.height);
  const rgba = g.getImageData(0, 0, frame.width, frame.height).data;
  const alpha = new Uint8Array(frame.width * frame.height);
  for (let i = 0; i < alpha.length; i++) alpha[i] = rgba[i * 4 + 3];
  return new AlphaMask(frame.width, frame.height, alpha);
}

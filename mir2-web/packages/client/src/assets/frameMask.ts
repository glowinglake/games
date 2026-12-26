// The opaque pixels of a frame, for mouse picking (TActor.CheckSelect reads m_BodySurface.Pixels). Built on the first
// pick of a frame by reading its atlas rectangle back from the page image, then cached per frame.
import type { FrameTexture } from './libLoader';

/** Row-major, 1 = opaque. */
export interface FrameMask {
  width: number;
  height: number;
  bits: Uint8Array;
}

const masks = new WeakMap<FrameTexture, FrameMask | null>();

/** Reads one frame's RGBA pixels; null when no canvas is available (tests) or the page cannot be read. */
export type PixelReader = (f: FrameTexture) => Uint8ClampedArray | null;

let reader: PixelReader = readPixels;

/** Tests: replace the pixel reader (no canvas in Node). */
export function setPixelReader(r: PixelReader | null): void {
  reader = r ?? readPixels;
}

function readPixels(f: FrameTexture): Uint8ClampedArray | null {
  if (typeof OffscreenCanvas === 'undefined' || f.width <= 0 || f.height <= 0) return null;
  const image = f.texture.source.resource as CanvasImageSource | undefined;
  if (!image) return null;
  const fr = f.texture.frame;
  const canvas = new OffscreenCanvas(f.width, f.height);
  const g = canvas.getContext('2d', { willReadFrequently: true });
  if (!g) return null;
  try {
    g.drawImage(image, fr.x, fr.y, fr.width, fr.height, 0, 0, f.width, f.height);
    return g.getImageData(0, 0, f.width, f.height).data;
  } catch {
    return null;
  }
}

/** The opaque mask of a frame (alpha > 0; the converter makes colour 0 transparent), or null when it cannot be read. */
export function frameMask(f: FrameTexture): FrameMask | null {
  if (masks.has(f)) return masks.get(f) ?? null;
  const px = reader(f);
  let mask: FrameMask | null = null;
  if (px && px.length >= f.width * f.height * 4) {
    const bits = new Uint8Array(f.width * f.height);
    for (let i = 0; i < bits.length; i++) bits[i] = px[i * 4 + 3] > 0 ? 1 : 0;
    mask = { width: f.width, height: f.height, bits };
  }
  masks.set(f, mask);
  return mask;
}

/** Opaque pixel at (x, y) of the frame; outside the frame is transparent. */
export function maskAt(m: FrameMask, x: number, y: number): boolean {
  return x >= 0 && y >= 0 && x < m.width && y < m.height && m.bits[y * m.width + x] === 1;
}

/**
 * TActor.CheckSelect (Actor.pas:1947-1960): the pixel under the mouse and its 4 neighbours are all opaque, so a click on
 * a thin edge or a single stray pixel does not select.
 */
export function checkSelect(m: FrameMask, x: number, y: number): boolean {
  return maskAt(m, x, y) && maskAt(m, x - 1, y) && maskAt(m, x + 1, y) && maskAt(m, x, y - 1) && maskAt(m, x, y + 1);
}

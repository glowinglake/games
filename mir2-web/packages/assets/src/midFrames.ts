// Not Delphi (smoother animation): in-between frames. `<lib>_mid` has the frame count of `<lib>`; its frame i is the
// half-way mix of frames i and i + 1 (empty when either is empty). Frame numbers of the original library do not
// change, so the client can show frame i of `<lib>_mid` in the second half of the time of frame i.
// Method: pixel blend on a shared canvas (both frames placed by their offsets). Where both are opaque the colours mix;
// where only one is, the pixel keeps its colour at half alpha (a short motion ghost).
import type { FrameResult, Library } from './library';
import type { DecodedFrame } from './wzl';

/** The half-way mix of two frames, cropped to its opaque pixels; null when nothing is left. */
export function blendFrames(a: DecodedFrame, b: DecodedFrame): DecodedFrame | null {
  const x0 = Math.min(a.offX, b.offX);
  const y0 = Math.min(a.offY, b.offY);
  const x1 = Math.max(a.offX + a.width, b.offX + b.width);
  const y1 = Math.max(a.offY + a.height, b.offY + b.height);
  const w = x1 - x0;
  const h = y1 - y0;
  const out = new Uint8Array(w * h * 4);
  const at = (f: DecodedFrame, x: number, y: number): number => {
    const fx = x + x0 - f.offX;
    const fy = y + y0 - f.offY;
    return fx >= 0 && fy >= 0 && fx < f.width && fy < f.height ? (fy * f.width + fx) * 4 : -1;
  };
  let minX = w;
  let minY = h;
  let maxX = -1;
  let maxY = -1;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const ia = at(a, x, y);
      const ib = at(b, x, y);
      const aa = ia >= 0 ? a.rgba[ia + 3]! : 0;
      const ab = ib >= 0 ? b.rgba[ib + 3]! : 0;
      if (aa + ab === 0) continue;
      const o = (y * w + x) * 4;
      for (let k = 0; k < 3; k++) {
        const ca = ia >= 0 ? a.rgba[ia + k]! : 0;
        const cb = ib >= 0 ? b.rgba[ib + k]! : 0;
        out[o + k] = Math.round((ca * aa + cb * ab) / (aa + ab));
      }
      out[o + 3] = Math.round((aa + ab) / 2);
      if (x < minX) minX = x;
      if (y < minY) minY = y;
      if (x > maxX) maxX = x;
      if (y > maxY) maxY = y;
    }
  }
  if (maxX < 0) return null;
  const cw = maxX - minX + 1;
  const ch = maxY - minY + 1;
  const rgba = new Uint8Array(cw * ch * 4);
  for (let row = 0; row < ch; row++) {
    const from = ((minY + row) * w + minX) * 4;
    rgba.set(out.subarray(from, from + cw * 4), row * cw * 4);
  }
  return { width: cw, height: ch, offX: x0 + minX, offY: y0 + minY, rgba };
}

/** `<lib>_mid`: frame i = blendFrames(frame i, frame i + 1). */
export function midLibrary(src: Library): Library {
  return {
    name: `${src.name}_mid`,
    frameCount: src.frameCount,
    headerCount: src.frameCount,
    frame(index: number): FrameResult {
      if (index + 1 >= src.frameCount) return { kind: 'empty' };
      const a = src.frame(index);
      if (a.kind !== 'frame') return { kind: 'empty' };
      const b = src.frame(index + 1);
      if (b.kind !== 'frame') return { kind: 'empty' };
      const f = blendFrames(a.frame, b.frame);
      return f ? { kind: 'frame', frame: f } : { kind: 'empty' };
    },
  };
}

// Test helper: an in-memory Library.
import type { FrameResult, Library } from '../library';
import type { DecodedFrame } from '../wzl';

export function solidFrame(width: number, height: number, offX: number, offY: number, rgba: [number, number, number, number]): DecodedFrame {
  const data = new Uint8Array(width * height * 4);
  for (let i = 0; i < width * height; i++) data.set(rgba, i * 4);
  return { width, height, offX, offY, rgba: data };
}

export function fakeLibrary(name: string, frames: FrameResult[]): Library {
  return { name, frameCount: frames.length, headerCount: frames.length, frame: (i) => frames[i] };
}

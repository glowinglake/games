import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { openAtlasLibrary } from './atlasLibrary';
import { writeLibraryAtlas } from './atlasWriter';
import type { FrameResult } from './library';
import { blendFrames, midLibrary } from './midFrames';
import { fakeLibrary, solidFrame } from './testing/fakeLibrary';

const px = (f: { width: number; rgba: Uint8Array }, x: number, y: number) => Array.from(f.rgba.subarray((y * f.width + x) * 4, (y * f.width + x) * 4 + 4));

describe('blendFrames', () => {
  it('mixes the colours where both frames are opaque', () => {
    const f = blendFrames(solidFrame(2, 2, 0, 0, [200, 0, 0, 255]), solidFrame(2, 2, 0, 0, [0, 100, 0, 255]))!;
    expect([f.width, f.height, f.offX, f.offY]).toEqual([2, 2, 0, 0]);
    expect(px(f, 1, 1)).toEqual([100, 50, 0, 255]);
  });

  it('places the frames by their offsets and keeps a half-alpha ghost where only one is opaque', () => {
    const f = blendFrames(solidFrame(2, 1, -3, 5, [10, 20, 30, 255]), solidFrame(2, 1, -2, 5, [50, 60, 70, 255]))!;
    expect([f.width, f.height, f.offX, f.offY]).toEqual([3, 1, -3, 5]);
    expect(px(f, 0, 0)).toEqual([10, 20, 30, 128]);
    expect(px(f, 1, 0)).toEqual([30, 40, 50, 255]);
    expect(px(f, 2, 0)).toEqual([50, 60, 70, 128]);
  });

  it('weights the colour by alpha and crops to the opaque pixels', () => {
    const a = solidFrame(4, 4, 0, 0, [0, 0, 0, 0]);
    a.rgba.set([255, 255, 255, 255], (1 * 4 + 1) * 4);
    const b = solidFrame(1, 1, 1, 1, [0, 0, 0, 85]);
    const f = blendFrames(a, b)!;
    expect([f.width, f.height, f.offX, f.offY]).toEqual([1, 1, 1, 1]);
    expect(px(f, 0, 0)).toEqual([191, 191, 191, 170]);
  });

  it('gives null when nothing is opaque', () => {
    expect(blendFrames(solidFrame(1, 1, 0, 0, [9, 9, 9, 0]), solidFrame(1, 1, 0, 0, [9, 9, 9, 0]))).toBeNull();
  });
});

describe('midLibrary', () => {
  const src = fakeLibrary('magic', [
    { kind: 'frame', frame: solidFrame(1, 1, 0, 0, [0, 0, 0, 255]) },
    { kind: 'frame', frame: solidFrame(1, 1, 0, 0, [100, 100, 100, 255]) },
    { kind: 'empty' },
    { kind: 'frame', frame: solidFrame(1, 1, 0, 0, [100, 100, 100, 255]) },
  ]);

  it('has the name <lib>_mid and the same frame count; frame i mixes frames i and i + 1', () => {
    const mid = midLibrary(src);
    expect([mid.name, mid.frameCount]).toEqual(['magic_mid', 4]);
    const f0 = mid.frame(0) as Extract<FrameResult, { kind: 'frame' }>;
    expect(px(f0.frame, 0, 0)).toEqual([50, 50, 50, 255]);
    expect(mid.frame(1).kind).toBe('empty');
    expect(mid.frame(2).kind).toBe('empty');
    expect(mid.frame(3).kind).toBe('empty');
  });

  it('round-trips through the atlas writer and openAtlasLibrary', () => {
    const out = mkdtempSync(path.join(tmpdir(), 'mid-'));
    writeLibraryAtlas(src, out, 'add');
    const back = openAtlasLibrary(path.join(out, 'magic'));
    expect(back.frameCount).toBe(4);
    expect(back.frame(2).kind).toBe('empty');
    writeLibraryAtlas(midLibrary(back), out, 'add');
    const mid = openAtlasLibrary(path.join(out, 'magic_mid'));
    const f0 = mid.frame(0) as Extract<FrameResult, { kind: 'frame' }>;
    expect(px(f0.frame, 0, 0)).toEqual([50, 50, 50, 255]);
    expect(mid.frame(1).kind).toBe('empty');
  });
});

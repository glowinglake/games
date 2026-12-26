import { mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { PNG } from 'pngjs';
import { describe, expect, it } from 'vitest';
import { decodeAtlasIndex, EMPTY_PAGE, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import { CHUNK_SIZE, writeLibraryAtlas } from './atlasWriter';
import type { FrameResult } from './library';
import { fakeLibrary, solidFrame } from './testing/fakeLibrary';

function frames(count: number): FrameResult[] {
  return Array.from({ length: count }, (_, i): FrameResult => {
    if (i === 1) return { kind: 'empty' };
    if (i === 2) return { kind: 'error', message: 'broken' };
    return { kind: 'frame', frame: solidFrame((i % 7) + 1, (i % 5) + 1, i, -i, [i % 256, 10, 20, 255]) };
  });
}

function pixel(png: PNG, x: number, y: number): number[] {
  const o = (y * png.width + x) * 4;
  return Array.from(png.data.subarray(o, o + 4));
}

describe('writeLibraryAtlas', () => {
  const out = mkdtempSync(path.join(tmpdir(), 'mir2-atlas-'));
  const report = writeLibraryAtlas(fakeLibrary('fake', frames(1203)), out, 'add');
  const dir = path.join(out, 'fake');
  const manifest = JSON.parse(readFileSync(path.join(dir, 'manifest.json'), 'utf8')) as LibraryManifest;

  it('reports decoded, empty and error frames', () => {
    expect(report).toMatchObject({ name: 'fake', frameCount: 1203, headerCount: 1203, decoded: 1201, empty: 1 });
    expect(report.errors).toEqual([{ index: 2, message: 'broken' }]);
    expect(JSON.parse(readFileSync(path.join(dir, 'report.json'), 'utf8'))).toEqual(report);
  });

  it('writes a manifest with chunks of 1000 frames', () => {
    expect(CHUNK_SIZE).toBe(1000);
    expect(manifest).toMatchObject({ name: 'fake', frameCount: 1203, chunkSize: 1000, blend: 'add' });
    expect(manifest.chunks.map((c) => c.idx)).toEqual(['c0.idx', 'c1.idx']);
  });

  it('writes index entries that point at the right pixels', () => {
    for (const frameIndex of [0, 999, 1000, 1202]) {
      const c = Math.floor(frameIndex / CHUNK_SIZE);
      const index = decodeAtlasIndex(readFileSync(path.join(dir, manifest.chunks[c].idx)));
      const e = index.entries[frameIndex - c * CHUNK_SIZE];
      expect(e).toMatchObject({ w: (frameIndex % 7) + 1, h: (frameIndex % 5) + 1, offX: frameIndex, offY: 0 - frameIndex });
      const png = PNG.sync.read(readFileSync(path.join(dir, manifest.chunks[c].pages[e.page])));
      expect(pixel(png, e.x, e.y)).toEqual([frameIndex % 256, 10, 20, 255]);
      expect(pixel(png, e.x + e.w - 1, e.y + e.h - 1)).toEqual([frameIndex % 256, 10, 20, 255]);
    }
  });

  it('marks empty and error frames with the empty page', () => {
    const index = decodeAtlasIndex(readFileSync(path.join(dir, 'c0.idx')));
    expect(index.entries).toHaveLength(1000);
    expect(index.entries[1].page).toBe(EMPTY_PAGE);
    expect(index.entries[2].page).toBe(EMPTY_PAGE);
    expect(decodeAtlasIndex(readFileSync(path.join(dir, 'c1.idx'))).entries).toHaveLength(203);
  });
});
